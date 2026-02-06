# Code Review Report: orders.py

> **Reviewer:** @Reviewer  
> **Файл:** `backend/app/models/orders.py`  
> **Дата:** 2026-02-05  
> **Вердикт:** 🟡 Требуются правки

---

## Результат проверки

### ✅ Соответствует PROJECT_PLAN.md

| Пункт | Статус |
|-------|--------|
| Поля `robokassa_inv_id`, `robokassa_op_key`, `sbp_qr_url` | ✅ Есть |
| Enum `OrderStatus` с нужными статусами | ✅ Есть |
| Индексы по `user_id`, `status` | ✅ Есть |
| UUID первичный ключ | ✅ Есть |
| Временные метки `created_at`, `paid_at`, `expires_at` | ✅ Есть |

---

## ⚠️ Замечания (3 шт.)

### 1. [MEDIUM] Отсутствует связь с таблицей `servers`

**Проблема:** В `PROJECT_PLAN.md` (ER-диаграмма) указано, что `vpn_keys` связаны с `servers`, но в модели `Order` нет прямого или косвенного указания на сервер для будущей привязки.

**Рекомендация:** Это не блокер для `Order`, но при создании `VPNKey` убедиться в связи.

**Статус:** ℹ️ Информационно

---

### 2. [LOW] Закомментированные relationships

**Проблема:** Строки 89-91 содержат закомментированный код:
```python
# user = relationship("User", back_populates="orders")
# vpn_key = relationship("VPNKey", back_populates="order")
```

**Рекомендация:** Это ожидаемо до создания моделей `User`/`VPNKey`, но добавить TODO-маркер:
```python
# TODO: Раскомментировать после создания моделей User и VPNKey
```

**Статус:** 💡 Рекомендация

---

### 3. [MEDIUM] Нет валидации переходов статусов

**Проблема:** Методы `mark_paid()`, `mark_failed()`, `mark_expired()` не проверяют текущий статус перед изменением. Возможны некорректные переходы (например, `PAID` → `EXPIRED`).

**Рекомендация @Backend_dev:**  
Добавить проверку допустимых переходов:

```python
ALLOWED_TRANSITIONS = {
    OrderStatus.PENDING: {OrderStatus.PAID, OrderStatus.FAILED, OrderStatus.EXPIRED},
    OrderStatus.PAID: {OrderStatus.REFUNDED},
    OrderStatus.FAILED: set(),
    OrderStatus.EXPIRED: set(),
    OrderStatus.REFUNDED: set(),
}

def _transition_to(self, new_status: OrderStatus) -> None:
    """Безопасный переход в новый статус."""
    current = OrderStatus(self.status)
    if new_status not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ValueError(f"Недопустимый переход: {current} → {new_status}")
    self.status = new_status.value
    if new_status == OrderStatus.PAID:
        self.paid_at = datetime.now(timezone.utc)

def mark_paid(self) -> None:
    self._transition_to(OrderStatus.PAID)
```

**Статус:** 🔧 Требует исправления

---

## 🔒 Проверка безопасности

| Критерий | Результат |
|----------|-----------|
| Проверка initData | ⚪ N/A (модель данных, не API) |
| SQL Injection защита | ✅ SQLAlchemy ORM |
| Валидация входных данных | 🟡 Нужна в сервисном слое |

---

## Итог

**Блокирующих ошибок нет.** Модель соответствует схеме БД из `PROJECT_PLAN.md`.

**Обязательно исправить:** Замечание #3 (валидация переходов статусов) — важно для корректной бизнес-логики СБП.

---

## Указания для @Backend_dev

1. Добавить словарь `ALLOWED_TRANSITIONS` и метод `_transition_to()` в класс `Order`
2. Переписать методы `mark_paid()`, `mark_failed()`, `mark_expired()` через `_transition_to()`
3. Добавить TODO-комментарий к закомментированным relationships

После исправлений — повторный review не требуется.
