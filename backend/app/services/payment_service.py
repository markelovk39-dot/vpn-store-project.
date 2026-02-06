# backend/app/services/payment_service.py
"""
Robokassa payment service.

Implements:
- Order creation with MD5 signature
- SBP QR code generation
- Webhook signature verification
- Key activation on successful payment

Signature formulas (from Robokassa docs):
- Create: MD5(MerchantLogin:OutSum:InvId:Password1)
- Webhook: MD5(OutSum:InvId:Password2)
"""

import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.orders import Order, OrderStatus
from app.models.vpn_keys import VPNKey


class PaymentService:
    """
    Service for Robokassa payment operations.
    
    Uses Decimal for all monetary operations to avoid floating point errors.
    """
    
    # Robokassa endpoints
    ROBOKASSA_URL = "https://auth.robokassa.ru/Merchant/Index.aspx"
    ROBOKASSA_TEST_URL = "https://auth.robokassa.ru/Merchant/Index.aspx"
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.merchant_login = settings.robokassa_login
        self.password1 = settings.robokassa_password1
        self.password2 = settings.robokassa_password2
        self.is_test = settings.robokassa_test_mode

    # ========== Signature Generation ==========

    def _generate_signature(
        self,
        out_sum: Decimal,
        inv_id: int,
        password: str,
        receipt: Optional[str] = None
    ) -> str:
        """
        Generate MD5 signature for Robokassa.
        
        Formula: MD5(MerchantLogin:OutSum:InvId:Password)
        
        Args:
            out_sum: Payment amount (Decimal for precision)
            inv_id: Invoice ID
            password: Password1 or Password2
            receipt: Optional receipt JSON (for fiscalization)
            
        Returns:
            MD5 hash in lowercase hex
        """
        # Format amount with 2 decimal places
        amount_str = f"{out_sum:.2f}"
        
        if receipt:
            # With receipt: MerchantLogin:OutSum:InvId:Receipt:Password
            signature_string = f"{self.merchant_login}:{amount_str}:{inv_id}:{receipt}:{password}"
        else:
            # Standard: MerchantLogin:OutSum:InvId:Password
            signature_string = f"{self.merchant_login}:{amount_str}:{inv_id}:{password}"
        
        return hashlib.md5(signature_string.encode("utf-8")).hexdigest()

    def verify_webhook_signature(
        self,
        out_sum: str,
        inv_id: int,
        signature: str
    ) -> bool:
        """
        Verify webhook signature from Robokassa.
        
        Formula: MD5(OutSum:InvId:Password2)
        
        Args:
            out_sum: Amount string from webhook
            inv_id: Invoice ID
            signature: SignatureValue from webhook
            
        Returns:
            True if signature is valid
        """
        # Parse amount as Decimal for precision
        amount = Decimal(out_sum)
        expected_string = f"{amount:.2f}:{inv_id}:{self.password2}"
        expected_hash = hashlib.md5(expected_string.encode("utf-8")).hexdigest()
        
        # Case-insensitive comparison
        return expected_hash.lower() == signature.lower()

    # ========== Order Operations ==========

    async def get_next_inv_id(self) -> int:
        """Get next available invoice ID."""
        stmt = select(func.coalesce(func.max(Order.robokassa_inv_id), 0))
        result = await self.db.execute(stmt)
        max_id = result.scalar() or 0
        return max_id + 1

    async def create_order(
        self,
        user_id: int,
        vpn_key_id: str,
        amount: Decimal,
        description: str = "VPN Key Purchase"
    ) -> dict:
        """
        Create payment order and generate Robokassa payment data.
        
        Args:
            user_id: Telegram user ID
            vpn_key_id: UUID of VPN key to activate
            amount: Payment amount (Decimal)
            description: Payment description
            
        Returns:
            Dict with payment URL, QR data, and order info
        """
        # Get next invoice ID
        inv_id = await self.get_next_inv_id()
        
        # Generate signature
        signature = self._generate_signature(amount, inv_id, self.password1)
        
        # Create order
        order = Order(
            user_id=user_id,
            vpn_key_id=vpn_key_id,
            amount=amount,
            currency="RUB",
            status=OrderStatus.PENDING.value,
            robokassa_inv_id=inv_id,
        )
        
        self.db.add(order)
        await self.db.commit()
        await self.db.refresh(order)
        
        # Build payment URL
        base_url = self.ROBOKASSA_TEST_URL if self.is_test else self.ROBOKASSA_URL
        payment_url = (
            f"{base_url}"
            f"?MerchantLogin={self.merchant_login}"
            f"&OutSum={amount:.2f}"
            f"&InvId={inv_id}"
            f"&Description={description}"
            f"&SignatureValue={signature}"
        )
        
        if self.is_test:
            payment_url += "&IsTest=1"
        
        # SBP payment URL (auto-redirects to QR if supported)
        sbp_url = payment_url + "&IncCurrLabel=SBPQR"
        
        return {
            "order_id": str(order.id),
            "inv_id": inv_id,
            "amount": str(amount),
            "currency": "RUB",
            "status": order.status,
            "payment_url": payment_url,
            "sbp_url": sbp_url,
            "signature": signature,
        }

    async def get_order_by_inv_id(self, inv_id: int) -> Optional[Order]:
        """Get order by Robokassa invoice ID."""
        stmt = select(Order).where(Order.robokassa_inv_id == inv_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def process_webhook(
        self,
        out_sum: str,
        inv_id: int,
        signature: str
    ) -> tuple[bool, str]:
        """
        Process Robokassa payment webhook.
        
        1. Verify signature with Password2
        2. Update order status to 'paid'
        3. Activate VPN key
        
        Args:
            out_sum: Payment amount
            inv_id: Invoice ID
            signature: SignatureValue
            
        Returns:
            Tuple of (success, message)
        """
        # Verify signature
        if not self.verify_webhook_signature(out_sum, inv_id, signature):
            return False, "Invalid signature"
        
        # Get order
        order = await self.get_order_by_inv_id(inv_id)
        if not order:
            return False, f"Order not found: InvId={inv_id}"
        
        # Check if already processed
        if order.status == OrderStatus.PAID.value:
            return True, f"OK{inv_id}"  # Idempotent
        
        # Update order
        order.status = OrderStatus.PAID.value
        order.paid_at = datetime.now(timezone.utc)
        
        # Activate VPN key
        if order.vpn_key_id:
            stmt = select(VPNKey).where(VPNKey.id == order.vpn_key_id)
            result = await self.db.execute(stmt)
            vpn_key = result.scalar_one_or_none()
            
            if vpn_key:
                vpn_key.is_active = True
                vpn_key.updated_at = datetime.now(timezone.utc)
        
        await self.db.commit()
        
        return True, f"OK{inv_id}"

    async def get_user_orders(self, user_id: int) -> list[Order]:
        """Get all orders for a user."""
        stmt = (
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
