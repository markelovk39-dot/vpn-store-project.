# backend/app/models/servers.py
"""
SQLAlchemy модель Server для хранения VPN-серверов с Reality-параметрами.
"""

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text
)
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func

from app.db.base_class import Base

if TYPE_CHECKING:
    from app.models.vpn_keys import VPNKey


class Server(Base):
    """
    Модель VPN-сервера с Reality-конфигурацией.
    
    Attributes:
        id: Автоинкрементный ID
        name: Человекочитаемое имя (Frankfurt-1)
        address: IP-адрес или домен сервера
        port: Порт подключения (443 для Reality)
        public_key: Reality public key для клиентов
        private_key: Reality private key (хранить зашифрованным!)
        short_ids: JSON-массив short_id
        sni: Server Name Indication
    """
    __tablename__ = "servers"

    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Server identity
    name = Column(String(64), nullable=False)
    address = Column(String(255), nullable=False, unique=True)
    port = Column(Integer, default=443, nullable=False)
    
    # Reality parameters
    public_key = Column(String(64), nullable=False)
    private_key = Column(String(64), nullable=False)  # TODO: Encrypt with Fernet
    short_ids = Column(Text, nullable=False)  # JSON array: ["abc123", "def456"]
    sni = Column(String(255), nullable=False)
    
    # Monitoring
    is_online = Column(Boolean, default=True, nullable=False)
    max_users = Column(Integer, default=100, nullable=False)
    current_users = Column(Integer, default=0, nullable=False)
    
    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationships
    vpn_keys: Mapped[list["VPNKey"]] = relationship(
        "VPNKey",
        back_populates="server"
    )

    @property
    def has_capacity(self) -> bool:
        """Проверка наличия свободных слотов."""
        return self.current_users < self.max_users

    @property
    def load_percent(self) -> float:
        """Процент загрузки сервера."""
        if self.max_users == 0:
            return 100.0
        return (self.current_users / self.max_users) * 100

    def increment_users(self) -> None:
        """Увеличить счётчик пользователей."""
        self.current_users += 1

    def decrement_users(self) -> None:
        """Уменьшить счётчик пользователей."""
        if self.current_users > 0:
            self.current_users -= 1

    def __repr__(self) -> str:
        return f"<Server {self.id} {self.name} ({self.address}:{self.port})>"
