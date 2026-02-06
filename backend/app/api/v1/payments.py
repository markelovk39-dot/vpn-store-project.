# backend/app/api/v1/payments.py
"""
Payment API endpoints for Robokassa integration.

POST /payments/create — Create payment order
POST /payments/webhook — Robokassa callback (ResultURL)
GET /payments/ — List user's payment history
"""

from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.db.session import get_db
from app.models.users import User
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])


# ========== Schemas ==========

class PaymentCreateRequest(BaseModel):
    """Request to create a payment."""
    vpn_key_id: str = Field(..., description="UUID of VPN key to purchase")
    amount: Decimal = Field(..., gt=0, description="Payment amount in RUB")
    description: Optional[str] = Field("VPN Key Purchase", max_length=256)


class PaymentCreateResponse(BaseModel):
    """Response with payment data."""
    order_id: str
    inv_id: int
    amount: str
    currency: str
    status: str
    payment_url: str
    sbp_url: str


class PaymentOrderResponse(BaseModel):
    """Payment order details."""
    id: str
    amount: str
    currency: str
    status: str
    vpn_key_id: Optional[str]
    created_at: str
    paid_at: Optional[str]


class PaymentListResponse(BaseModel):
    """List of payment orders."""
    orders: list[PaymentOrderResponse]
    total: int


# ========== Endpoints ==========

@router.post("/create", response_model=PaymentCreateResponse)
async def create_payment(
    data: PaymentCreateRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a payment order for VPN key.
    
    Returns:
    - payment_url — Full Robokassa payment page URL
    - sbp_url — URL with SBP QR code option pre-selected
    
    The user should be redirected to payment_url or sbp_url.
    After successful payment, Robokassa will call our webhook.
    """
    service = PaymentService(db)
    
    try:
        result = await service.create_order(
            user_id=current_user.id,
            vpn_key_id=data.vpn_key_id,
            amount=data.amount,
            description=data.description or "VPN Key Purchase",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create order: {str(e)}",
        )
    
    return PaymentCreateResponse(
        order_id=result["order_id"],
        inv_id=result["inv_id"],
        amount=result["amount"],
        currency=result["currency"],
        status=result["status"],
        payment_url=result["payment_url"],
        sbp_url=result["sbp_url"],
    )


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Robokassa ResultURL webhook handler.
    
    Robokassa sends POST with form data:
    - OutSum: Payment amount
    - InvId: Invoice ID
    - SignatureValue: MD5(OutSum:InvId:Password2)
    
    Must return "OK{InvId}" on success.
    
    Security:
    - Verifies signature using Password2
    - Idempotent (can be called multiple times)
    """
    # Parse form data
    form = await request.form()
    
    out_sum = form.get("OutSum")
    inv_id_str = form.get("InvId")
    signature = form.get("SignatureValue")
    
    # Validate required fields
    if not all([out_sum, inv_id_str, signature]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required fields: OutSum, InvId, SignatureValue",
        )
    
    try:
        inv_id = int(inv_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid InvId format",
        )
    
    # Process webhook
    service = PaymentService(db)
    success, message = await service.process_webhook(
        out_sum=out_sum,
        inv_id=inv_id,
        signature=signature,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )
    
    # Robokassa expects plain text "OK{InvId}"
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(content=message)


@router.get("/", response_model=PaymentListResponse)
async def list_payments(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Get list of user's payment orders."""
    service = PaymentService(db)
    orders = await service.get_user_orders(current_user.id)
    
    return PaymentListResponse(
        orders=[
            PaymentOrderResponse(
                id=str(order.id),
                amount=str(order.amount),
                currency=order.currency,
                status=order.status,
                vpn_key_id=str(order.vpn_key_id) if order.vpn_key_id else None,
                created_at=order.created_at.isoformat(),
                paid_at=order.paid_at.isoformat() if order.paid_at else None,
            )
            for order in orders
        ],
        total=len(orders),
    )


@router.get("/{order_id}")
async def get_payment(
    order_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Get details of a specific payment order."""
    from sqlalchemy import select
    from app.models.orders import Order
    
    stmt = select(Order).where(
        Order.id == str(order_id),
        Order.user_id == current_user.id
    )
    result = await db.execute(stmt)
    order = result.scalar_one_or_none()
    
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    
    return PaymentOrderResponse(
        id=str(order.id),
        amount=str(order.amount),
        currency=order.currency,
        status=order.status,
        vpn_key_id=str(order.vpn_key_id) if order.vpn_key_id else None,
        created_at=order.created_at.isoformat(),
        paid_at=order.paid_at.isoformat() if order.paid_at else None,
    )
