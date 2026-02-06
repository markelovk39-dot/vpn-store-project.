# backend/app/models/__init__.py
"""
Экспорт всех SQLAlchemy моделей.

Порядок импорта важен для корректной работы relationships:
1. Base (в base_class.py)
2. Модели без FK
3. Модели с FK
"""

from app.models.users import User
from app.models.servers import Server
from app.models.vpn_keys import VPNKey, VPNProtocol
from app.models.orders import Order, OrderStatus

__all__ = [
    # Models
    "User",
    "Server",
    "VPNKey",
    "Order",
    # Enums
    "VPNProtocol",
    "OrderStatus",
]
