# backend/app/models/orders.py
"""
SQLAlchemy модель Order для хранения заказов с интеграцией Robokassa/СБП.
"""

from enum import Enum
from uuid import uuid4
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger, Column, DateTime, ForeignKey, Index,
    Integer, Numeric, String, Text
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base


class OrderStatus(str, Enum):
    """Статусы жизненного цикла заказа."""
    PENDING = "pending"       # Ожидает оплаты
    PAID = "paid"             # Успешно оплачен
    FAILED = "failed"         # Ошибка оплаты
    REFUNDED = "refunded"     # Возврат средств
    EXPIRED = "expired"       # Истёк срок оплаты


class Order(Base):
    """
    Модель заказа с поддержкой СБП-платежей через Robokassa.
    
    Attributes:
        id: UUID первичный ключ
        user_id: Telegram ID пользователя (FK → users)
        vpn_key_id: UUID ключа, привязанного после оплаты (FK → vpn_keys)
        amount: Сумма заказа в валюте currency
        currency: Код валюты (RUB по умолчанию)
        status: Текущий статус заказа (OrderStatus)
        robokassa_inv_id: Уникальный номер счёта в Robokassa
        robokassa_op_key: Ключ операции для запросов статуса
        sbp_qr_url: URL для QR-кода СБП (https://qr.nspk.ru/...)
        sbp_payload: Сырые данные для генерации QR
    """
    __tablename__ = "orders"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Foreign keys
    user_id = Column(
        BigInteger, 
        ForeignKey("users.id", ondelete="CASCADE"), 
        nullable=False,
        index=True
    )
    vpn_key_id = Column(
        UUID(as_uuid=True), 
        ForeignKey("vpn_keys.id", ondelete="SET NULL"), 
        nullable=True  # Привязывается после успешной оплаты
    )

    # Payment info
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="RUB", nullable=False)
    status = Column(
        String(32), 
        default=OrderStatus.PENDING.value, 
        nullable=False,
        index=True
    )

    # Robokassa / SBP integration
    robokassa_inv_id = Column(Integer, unique=True, index=True)
    robokassa_op_key = Column(String(128), nullable=True)
    sbp_qr_url = Column(Text, nullable=True)
    sbp_payload = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        nullable=False
    )
    paid_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="orders")
    vpn_key: Mapped["VPNKey"] = relationship("VPNKey", back_populates="order")

    __table_args__ = (
        Index("idx_orders_user_status", "user_id", "status"),
    )

    # Допустимые переходы статусов для бизнес-логики СБП
    ALLOWED_TRANSITIONS: dict[str, set[str]] = {
        OrderStatus.PENDING.value: {
            OrderStatus.PAID.value, 
            OrderStatus.FAILED.value, 
            OrderStatus.EXPIRED.value
        },
        OrderStatus.PAID.value: {OrderStatus.REFUNDED.value},
        OrderStatus.FAILED.value: set(),
        OrderStatus.EXPIRED.value: set(),
        OrderStatus.REFUNDED.value: set(),
    }

    def _transition_to(self, new_status: OrderStatus) -> None:
        """
        Безопасный переход в новый статус с валидацией.
        
        Raises:
            ValueError: Если переход недопустим.
        """
        allowed = self.ALLOWED_TRANSITIONS.get(self.status, set())
        if new_status.value not in allowed:
            raise ValueError(
                f"Недопустимый переход статуса: {self.status} → {new_status.value}"
            )
        self.status = new_status.value
        if new_status == OrderStatus.PAID:
            self.paid_at = datetime.now(timezone.utc)

    def is_expired(self) -> bool:
        """Проверка истечения срока оплаты."""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def is_pending(self) -> bool:
        """Проверка, что заказ ожидает оплаты."""
        return self.status == OrderStatus.PENDING.value

    def can_transition_to(self, new_status: OrderStatus) -> bool:
        """Проверка возможности перехода в указанный статус."""
        allowed = self.ALLOWED_TRANSITIONS.get(self.status, set())
        return new_status.value in allowed

    def mark_paid(self) -> None:
        """Пометить заказ как оплаченный."""
        self._transition_to(OrderStatus.PAID)

    def mark_failed(self) -> None:
        """Пометить заказ как неуспешный."""
        self._transition_to(OrderStatus.FAILED)

    def mark_expired(self) -> None:
        """Пометить заказ как просроченный."""
        self._transition_to(OrderStatus.EXPIRED)

    def mark_refunded(self) -> None:
        """Пометить заказ как возвращённый."""
        self._transition_to(OrderStatus.REFUNDED)

    def __repr__(self) -> str:
        return f"<Order {self.id} user={self.user_id} status={self.status} amount={self.amount}>"

