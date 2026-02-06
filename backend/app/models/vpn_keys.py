# backend/app/models/vpn_keys.py
"""
SQLAlchemy модель VPNKey для хранения ключей VLESS/Reality.
Соответствует Input спецификации config_gen.md: UserUUID, ServerNode, TransportParams.
"""

from enum import Enum
from uuid import uuid4
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, ForeignKey, Index,
    Integer, String, Text
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base

if TYPE_CHECKING:
    from app.models.users import User
    from app.models.servers import Server
    from app.models.orders import Order


class VPNProtocol(str, Enum):
    """Поддерживаемые VPN-протоколы."""
    VLESS = "vless"
    # Можно добавить в будущем: VMESS, TROJAN


class VPNKey(Base):
    """
    Модель VPN-ключа с VLESS/Reality параметрами.
    
    Соответствует config_gen.md:
    - Input: UserUUID (self.uuid), ServerNode (self.server), TransportParams
    - Validation: flow=xtls-rprx-vision, port=443
    
    Attributes:
        id: UUID первичный ключ
        user_id: Telegram ID владельца
        server_id: ID сервера
        uuid: Client UUID для VLESS-подключения
        protocol: Протокол (vless)
        flow: XTLS flow для Reality
        public_key: Reality public key
        short_id: Reality short_id
        sni: Server Name Indication
        fingerprint: TLS fingerprint (chrome по умолчанию)
    """
    __tablename__ = "vpn_keys"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Foreign keys
    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    server_id = Column(
        Integer,
        ForeignKey("servers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    
    # VLESS Connection params (Input для config_gen)
    uuid = Column(UUID(as_uuid=True), nullable=False, default=uuid4)
    protocol = Column(
        String(16), 
        default=VPNProtocol.VLESS.value, 
        nullable=False
    )
    flow = Column(String(32), default="xtls-rprx-vision", nullable=False)
    
    # Reality-specific params
    # public_key берётся из server, но может быть переопределён
    short_id = Column(String(16), nullable=True)
    sni = Column(String(255), nullable=False)
    fingerprint = Column(String(32), default="chrome", nullable=False)
    
    # Metadata
    name = Column(String(128), nullable=False)  # Читаемое имя: "iPhone-Home"
    
    # Traffic & Limits
    traffic_limit = Column(BigInteger, nullable=True)  # NULL = unlimited
    traffic_used = Column(BigInteger, default=0, nullable=False)
    
    # Status
    expires_at = Column(DateTime(timezone=True), nullable=True)  # NULL = never
    is_active = Column(Boolean, default=True, nullable=False)
    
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
    user: Mapped["User"] = relationship("User", back_populates="vpn_keys")
    server: Mapped["Server"] = relationship("Server", back_populates="vpn_keys")
    order: Mapped["Order"] = relationship(
        "Order", 
        back_populates="vpn_key",
        uselist=False
    )

    __table_args__ = (
        Index("idx_vpn_keys_user_active", "user_id", "is_active"),
        Index("idx_vpn_keys_expires", "expires_at", 
              postgresql_where=("expires_at IS NOT NULL")),
    )

    # ========== Validation Methods (config_gen.md) ==========
    
    def validate_for_reality(self) -> bool:
        """
        Проверка соответствия требованиям Reality-протокола.
        Из config_gen.md: flow=xtls-rprx-vision, port=443
        """
        if self.flow != "xtls-rprx-vision":
            return False
        if self.server and self.server.port != 443:
            return False
        return True

    # ========== Traffic Methods ==========
    
    def add_traffic(self, bytes_used: int) -> None:
        """Добавить использованный трафик."""
        self.traffic_used += bytes_used
        self.updated_at = datetime.now(timezone.utc)

    def is_traffic_exceeded(self) -> bool:
        """Проверка превышения лимита трафика."""
        if self.traffic_limit is None:
            return False
        return self.traffic_used >= self.traffic_limit
    
    @property
    def traffic_remaining(self) -> int | None:
        """Оставшийся трафик в байтах. None = безлимит."""
        if self.traffic_limit is None:
            return None
        return max(0, self.traffic_limit - self.traffic_used)

    # ========== Expiration Methods ==========
    
    def is_expired(self) -> bool:
        """Проверка истечения срока действия."""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def is_valid(self) -> bool:
        """Комплексная проверка валидности ключа."""
        return (
            self.is_active and
            not self.is_expired() and
            not self.is_traffic_exceeded()
        )

    # ========== Deactivation ==========
    
    def deactivate(self) -> None:
        """Деактивировать ключ."""
        self.is_active = False
        self.updated_at = datetime.now(timezone.utc)

    def activate(self) -> None:
        """Активировать ключ."""
        self.is_active = True
        self.updated_at = datetime.now(timezone.utc)

    def __repr__(self) -> str:
        return f"<VPNKey {self.id} user={self.user_id} name={self.name} active={self.is_active}>"
