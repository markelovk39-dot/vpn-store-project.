# backend/app/models/users.py
"""
SQLAlchemy модель User для хранения Telegram-пользователей.
"""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, String
)
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base

if TYPE_CHECKING:
    from app.models.orders import Order
    from app.models.vpn_keys import VPNKey


class User(Base):
    """
    Модель пользователя Telegram.
    
    Attributes:
        id: Telegram user_id (используется как первичный ключ)
        username: @username в Telegram (nullable)
        first_name: Имя пользователя
        language_code: Код языка (ru, en, etc.)
        is_premium: Наличие Telegram Premium
    """
    __tablename__ = "users"

    # Primary key — Telegram user_id
    id = Column(BigInteger, primary_key=True, autoincrement=False)
    
    # Profile info
    username = Column(String(64), nullable=True, index=True)
    first_name = Column(String(128), nullable=False)
    language_code = Column(String(8), default="ru", nullable=False)
    is_premium = Column(Boolean, default=False, nullable=False)
    
    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Relationships
    orders: Mapped[list["Order"]] = relationship(
        "Order", 
        back_populates="user",
        cascade="all, delete-orphan"
    )
    vpn_keys: Mapped[list["VPNKey"]] = relationship(
        "VPNKey",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    def update_from_telegram(
        self, 
        username: str | None = None,
        first_name: str | None = None,
        language_code: str | None = None,
        is_premium: bool | None = None
    ) -> None:
        """Обновить данные пользователя из Telegram initData."""
        if username is not None:
            self.username = username
        if first_name is not None:
            self.first_name = first_name
        if language_code is not None:
            self.language_code = language_code
        if is_premium is not None:
            self.is_premium = is_premium
        self.updated_at = datetime.now(timezone.utc)

    def __repr__(self) -> str:
        return f"<User {self.id} @{self.username or 'no_username'}>"
