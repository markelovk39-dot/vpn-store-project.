# Code Review Report: Telegram Auth + JWT

> **Reviewer:** @Reviewer  
> **Файлы:** `core/auth.py`, `core/security.py`, `api/v1/auth.py`  
> **Дата:** 2026-02-05  
> **Вердикт:** ✅ Одобрено с рекомендациями

---

## Соответствие документации Telegram

| Требование | Реализация | Статус |
|------------|------------|--------|
| HMAC-SHA256 | `hmac.new(key, msg, hashlib.sha256)` | ✅ |
| Secret key = HMAC("WebAppData", bot_token) | Строка 68-72 в auth.py | ✅ |
| Data-check-string: sorted, newline-separated | `_build_data_check_string()` | ✅ |
| Exclude 'hash' from check string | Строка 147 | ✅ |
| Constant-time comparison | `hmac.compare_digest()` | ✅ |

---

## Проверка auth_date (Replay Attack Prevention)

| Проверка | Результат |
|----------|-----------|
| `auth_date` извлекается | ✅ Строка 90-93 |
| Проверка истечения | ✅ `_check_auth_date()` |
| Настраиваемый TTL | ✅ `init_data_expire_seconds = 86400` |

```python
def _check_auth_date(self, auth_date: int) -> bool:
    current_time = int(time.time())
    return (current_time - auth_date) <= self.expire_seconds
```
✅ Корректная реализация

---

## JWT Security

| Проверка | Результат |
|----------|-----------|
| HS256 алгоритм | ✅ Настраивается |
| Expiration (exp claim) | ✅ 7 дней по умолчанию |
| Subject (sub claim) | ✅ user_id |
| Issued at (iat claim) | ✅ |

---

## Потенциальные уязвимости

### ✅ Нет критических уязвимостей

### ⚠️ Рекомендации

1. **Rate limiting** — добавить ограничение на `/auth/login` (предотвращение брутфорса)
2. **Audit logging** — логировать неудачные попытки авторизации
3. **Token refresh** — рассмотреть refresh tokens для долгих сессий

---

## Итог

**Код одобрен.** Безопасность соответствует документации Telegram и лучшим практикам.
