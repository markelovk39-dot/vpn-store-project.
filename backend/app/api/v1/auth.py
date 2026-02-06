# backend/app/api/v1/auth.py
"""
Authentication endpoints for Telegram Mini App.
POST /auth/login - Validate initData and return JWT token.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import telegram_auth, TelegramUser
from app.core.security import create_access_token, TokenResponse
from app.db.session import get_db
from app.models.users import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    """Request body for login endpoint."""
    init_data: str


class LoginResponse(BaseModel):
    """Response for successful login."""
    access_token: str
    token_type: str = "bearer"
    expires_at: str
    user: dict


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    """
    Authenticate user via Telegram initData.
    
    1. Validates initData using HMAC-SHA256
    2. Checks auth_date is not expired
    3. Creates user if not exists
    4. Returns JWT token
    
    Args:
        request: LoginRequest with initData from Telegram.WebApp.initData
        db: Database session
        
    Returns:
        LoginResponse with JWT token and user info
        
    Raises:
        401: Invalid or expired initData
    """
    # Validate initData
    result = telegram_auth.validate(request.init_data)
    
    if not result.is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid initData: {result.error}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    tg_user: TelegramUser = result.user
    
    # Get or create user
    user = await _get_or_create_user(db, tg_user)
    
    # Generate JWT
    token, expires_at = create_access_token(
        user_id=user.id,
        username=user.username
    )
    
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        expires_at=expires_at.isoformat(),
        user={
            "id": user.id,
            "username": user.username,
            "first_name": user.first_name,
            "is_premium": user.is_premium,
        }
    )


async def _get_or_create_user(
    db: AsyncSession, 
    tg_user: TelegramUser
) -> User:
    """
    Get existing user or create new one from Telegram data.
    
    Args:
        db: Database session
        tg_user: Parsed Telegram user data
        
    Returns:
        User model instance
    """
    # Try to find existing user
    stmt = select(User).where(User.id == tg_user.id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if user:
        # Update user data if changed
        changed = False
        if user.username != tg_user.username:
            user.username = tg_user.username
            changed = True
        if user.first_name != tg_user.first_name:
            user.first_name = tg_user.first_name
            changed = True
        if user.is_premium != tg_user.is_premium:
            user.is_premium = tg_user.is_premium
            changed = True
        if user.language_code != tg_user.language_code:
            user.language_code = tg_user.language_code
            changed = True
            
        if changed:
            await db.commit()
            await db.refresh(user)
        
        return user
    
    # Create new user
    user = User(
        id=tg_user.id,
        username=tg_user.username,
        first_name=tg_user.first_name,
        language_code=tg_user.language_code,
        is_premium=tg_user.is_premium,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    
    return user
