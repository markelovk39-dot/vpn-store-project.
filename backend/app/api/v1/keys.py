# backend/app/api/v1/keys.py
"""
VPN Keys API endpoints.

GET /keys — List user's VPN keys
POST /keys — Create (purchase) a new key
GET /keys/{id}/config — Get VLESS connection string
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.db.session import get_db
from app.models.users import User
from app.services.vpn_service import VPNService

router = APIRouter(prefix="/keys", tags=["VPN Keys"])


# ========== Schemas ==========

class KeyCreate(BaseModel):
    """Request to create a new VPN key."""
    name: str = Field(..., min_length=1, max_length=128, description="Key name")
    duration_days: int = Field(30, ge=1, le=365, description="Validity period in days")
    traffic_limit_gb: Optional[int] = Field(None, ge=1, description="Traffic limit in GB")


class KeyResponse(BaseModel):
    """VPN key response model."""
    id: str
    name: str
    protocol: str
    is_active: bool
    traffic_used: int
    traffic_limit: Optional[int]
    expires_at: Optional[str]
    created_at: str
    
    class Config:
        from_attributes = True


class KeyListResponse(BaseModel):
    """List of VPN keys."""
    keys: list[KeyResponse]
    total: int


class KeyConfigResponse(BaseModel):
    """VPN key configuration response."""
    key_id: str
    key_name: str
    is_active: bool
    format: str
    config: dict


# ========== Endpoints ==========

@router.get("", response_model=KeyListResponse)
async def list_keys(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """
    Get list of user's VPN keys.
    
    Returns all keys owned by the authenticated user,
    sorted by creation date (newest first).
    """
    service = VPNService(db)
    keys = await service.get_user_keys(current_user.id)
    
    return KeyListResponse(
        keys=[
            KeyResponse(
                id=str(key.id),
                name=key.name,
                protocol=key.protocol,
                is_active=key.is_active,
                traffic_used=key.traffic_used,
                traffic_limit=key.traffic_limit,
                expires_at=key.expires_at.isoformat() if key.expires_at else None,
                created_at=key.created_at.isoformat(),
            )
            for key in keys
        ],
        total=len(keys),
    )


@router.post("", response_model=KeyResponse, status_code=status.HTTP_201_CREATED)
async def create_key(
    data: KeyCreate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new VPN key.
    
    The key is created in INACTIVE state.
    It will be activated after successful payment via Robokassa.
    
    Flow:
    1. POST /keys — create key (inactive)
    2. POST /payments/create — create payment order
    3. User pays via Robokassa
    4. Webhook activates the key
    """
    service = VPNService(db)
    
    try:
        key = await service.create_key(
            user_id=current_user.id,
            name=data.name,
            duration_days=data.duration_days,
            traffic_limit_gb=data.traffic_limit_gb,
            is_active=False,  # INACTIVE until payment!
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    
    return KeyResponse(
        id=str(key.id),
        name=key.name,
        protocol=key.protocol,
        is_active=key.is_active,
        traffic_used=key.traffic_used,
        traffic_limit=key.traffic_limit,
        expires_at=key.expires_at.isoformat() if key.expires_at else None,
        created_at=key.created_at.isoformat(),
    )


@router.get("/{key_id}/config", response_model=KeyConfigResponse)
async def get_key_config(
    key_id: UUID,
    format: str = Query("uri", regex="^(uri|json|yaml|all)$"),
    current_user: CurrentUser = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Get VPN connection configuration for a key.
    
    Formats:
    - `uri` — Universal VLESS:// URL (default)
    - `json` — JSON config for Way2Tunnel
    - `yaml` — YAML config for Koala Clash
    - `all` — All formats at once
    
    The key must be ACTIVE to get config.
    """
    service = VPNService(db)
    key = await service.get_key_by_id(str(key_id), current_user.id)
    
    if not key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Key not found",
        )
    
    if not key.is_active:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Key is not active. Please complete payment first.",
        )
    
    if key.is_expired():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Key has expired",
        )
    
    try:
        config = await service.get_key_config(key, format)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    
    return KeyConfigResponse(
        key_id=str(key.id),
        key_name=key.name,
        is_active=key.is_active,
        format=format,
        config=config,
    )


@router.get("/{key_id}", response_model=KeyResponse)
async def get_key(
    key_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Get details of a specific VPN key."""
    service = VPNService(db)
    key = await service.get_key_by_id(str(key_id), current_user.id)
    
    if not key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Key not found",
        )
    
    return KeyResponse(
        id=str(key.id),
        name=key.name,
        protocol=key.protocol,
        is_active=key.is_active,
        traffic_used=key.traffic_used,
        traffic_limit=key.traffic_limit,
        expires_at=key.expires_at.isoformat() if key.expires_at else None,
        created_at=key.created_at.isoformat(),
    )
