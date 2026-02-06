# Code Review Report: Robokassa Integration

> **Reviewer:** @Reviewer  
> **Файлы:** `services/payment_service.py`, `api/v1/payments.py`  
> **Дата:** 2026-02-05  
> **Вердикт:** ✅ Одобрено

---

## Безопасность подписей

| Проверка | Реализация | Статус |
|----------|------------|--------|
| Create signature | `MD5(Login:OutSum:InvId:Password1)` | ✅ |
| Webhook signature | `MD5(OutSum:InvId:Password2)` | ✅ |
| Password1 vs Password2 | Различаются правильно | ✅ |
| Case-insensitive compare | `.lower() == .lower()` | ✅ |

### Пример подписи:
```python
# Create:
"merchant:100.00:123:password1" → MD5 → signature

# Webhook verify:
"100.00:123:password2" → MD5 → expected
```

---

## Decimal для денег

| Проверка | Статус |
|----------|--------|
| `amount: Decimal` в аргументах | ✅ |
| `f"{amount:.2f}"` форматирование | ✅ |
| Pydantic schema: `Decimal` | ✅ |
| PostgreSQL: `Numeric(10,2)` | ✅ (из модели Order) |

**Нет floating-point ошибок округления.**

---

## Webhook Security

| Проверка | Статус |
|----------|--------|
| Signature verification | ✅ Первым делом |
| Idempotency | ✅ Повторный вызов = OK |
| Key activation | ✅ `vpn_key.is_active = True` |
| Response format | ✅ `PlainTextResponse("OK{InvId}")` |

---

## SBP Integration

```python
sbp_url = payment_url + "&IncCurrLabel=SBPQR"
```

✅ Корректный параметр для СБП QR-кода

---

## Итог

**Код одобрен.** Подписи соответствуют документации Robokassa, Decimal используется везде.
