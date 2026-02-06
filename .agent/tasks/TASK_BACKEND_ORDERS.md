# Техническое задание: Модель Orders (SQLAlchemy)

> **Исполнитель:** @Backend_dev  
> **Приоритет:** 🔴 Высокий  
> **Статус:** ✅ Выполнено  
> **Создано:** 2026-02-05  
> **Завершено:** 2026-02-05

---

## 1. Цель задачи

Создать файл `backend/app/models/orders.py` с SQLAlchemy-моделью для таблицы заказов с поддержкой **СБП-оплаты через Robokassa**.

---

## 2. Требования к модели

### 2.1 Основные поля

| Поле | Тип SQLAlchemy | PostgreSQL | Описание |
|------|----------------|------------|----------|
| `id` | `UUID` | `UUID PRIMARY KEY` | Первичный ключ, `default=uuid4` |
| `user_id` | `BigInteger` | `BIGINT NOT NULL` | FK → `users.id` |
| `vpn_key_id` | `UUID` | `UUID` | FK → `vpn_keys.id` (nullable до оплаты) |
| `amount` | `Numeric(10, 2)` | `DECIMAL(10,2)` | Сумма заказа |
| `currency` | `String(3)` | `VARCHAR(3)` | Валюта, default = `'RUB'` |
| `status` | `String(32)` | `VARCHAR(32)` | Статус заказа (см. п. 2.2) |

### 2.2 Статусы заказа (Enum)

```python
class OrderStatus(str, Enum):
    PENDING = "pending"       # Ожидает оплаты
    PAID = "paid"             # Успешно оплачен
    FAILED = "failed"         # Ошибка оплаты
    REFUNDED = "refunded"     # Возврат средств
    EXPIRED = "expired"       # Истёк срок оплаты
```

### 2.3 Поля интеграции с Robokassa (СБП)

| Поле | Тип | Описание |
|------|-----|----------|
| `robokassa_inv_id` | `Integer` | InvId из Robokassa (уникальный номер счёта) |
| `robokassa_op_key` | `String(128)` | Ключ операции (для запросов статуса) |
| `sbp_qr_url` | `Text` | URL для QR-кода (`https://qr.nspk.ru/...`) |
| `sbp_payload` | `Text` | Сырые данные для генерации QR (опционально) |

### 2.4 Временные метки

| Поле | Тип | Описание |
|------|-----|----------|
| `created_at` | `DateTime(timezone=True)` | Дата создания, `server_default=func.now()` |
| `paid_at` | `DateTime(timezone=True)` | Дата подтверждения оплаты (nullable) |
| `expires_at` | `DateTime(timezone=True)` | Срок действия счёта (15 мин от создания) |

---

## 3. Связи (Relationships)

```python
# В модели Order:
user = relationship("User", back_populates="orders")
vpn_key = relationship("VPNKey", back_populates="order")

# В модели User (добавить):
orders = relationship("Order", back_populates="user")

# В модели VPNKey (добавить):
order = relationship("Order", back_populates="vpn_key", uselist=False)
```

---

## 4. Индексы

```python
__table_args__ = (
    Index("idx_orders_user", "user_id"),
    Index("idx_orders_status", "status"),
    Index("idx_orders_robokassa_inv", "robokassa_inv_id", unique=True),
)
```

---

## 5. Пример реализации

```python
# backend/app/models/orders.py

from enum import Enum
from uuid import uuid4
from datetime import datetime, timedelta, timezone

from sqlalchemy import (
    BigInteger, Column, DateTime, ForeignKey, Index,
    Integer, Numeric, String, Text
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base_class import Base


class OrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    EXPIRED = "expired"


class Order(Base):
    __tablename__ = "orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    vpn_key_id = Column(UUID(as_uuid=True), ForeignKey("vpn_keys.id"), nullable=True)

    # Payment info
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="RUB", nullable=False)
    status = Column(String(32), default=OrderStatus.PENDING.value, nullable=False)

    # Robokassa / SBP integration
    robokassa_inv_id = Column(Integer, unique=True, index=True)
    robokassa_op_key = Column(String(128))
    sbp_qr_url = Column(Text)
    sbp_payload = Column(Text)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    paid_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user = relationship("User", back_populates="orders")
    vpn_key = relationship("VPNKey", back_populates="order")

    __table_args__ = (
        Index("idx_orders_user", "user_id"),
        Index("idx_orders_status", "status"),
    )

    def is_expired(self) -> bool:
        """Проверка истечения срока оплаты."""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def mark_paid(self) -> None:
        """Пометить заказ как оплаченный."""
        self.status = OrderStatus.PAID.value
        self.paid_at = datetime.now(timezone.utc)
```

---

## 6. Зависимости

- [ ] Убедиться, что существует `backend/app/db/base_class.py` с `Base`
- [ ] Создать/обновить модели `User` и `VPNKey` для relationship
- [ ] Создать Alembic-миграцию после создания модели

---

## 7. Критерии приёмки

- [ ] Файл `backend/app/models/orders.py` создан
- [ ] Все поля из п. 2 присутствуют
- [ ] Enum `OrderStatus` определён
- [ ] Индексы по `user_id`, `status`, `robokassa_inv_id` настроены
- [ ] Код соответствует async-паттернам (использовать `AsyncSession` при запросах)
- [ ] Нет ошибок при запуске `alembic revision --autogenerate`

---

## 8. Связанные документы

- [PROJECT_PLAN.md](file:///c:/Users/%D0%9A%D0%B8%D1%80%D0%B8%D0%BB%D0%BB/.gemini/antigravity/vpn_project/PROJECT_PLAN.md) — схема БД (раздел 2.3)
- [sbp_integration.md](file:///c:/Users/%D0%9A%D0%B8%D1%80%D0%B8%D0%BB%D0%BB/.gemini/antigravity/vpn_project/.agent/skills/sbp_integration.md) — логика СБП
- [backend_dev.md](file:///c:/Users/%D0%9A%D0%B8%D1%80%D0%B8%D0%BB%D0%BB/.gemini/antigravity/vpn_project/.agent/roles/backend_dev.md) — роль исполнителя
