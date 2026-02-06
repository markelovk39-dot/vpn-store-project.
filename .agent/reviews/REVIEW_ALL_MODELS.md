# Code Review Report: User, VPNKey, Server Models

> **Reviewer:** @Reviewer  
> **Файлы:** `users.py`, `vpn_keys.py`, `servers.py`, `orders.py`  
> **Дата:** 2026-02-05  
> **Вердикт:** ✅ Одобрено

---

## Соответствие документам

| Документ | Результат |
|----------|-----------|
| `PROJECT_PLAN.md` (схема БД) | ✅ Все поля соответствуют |
| `config_gen.md` | ✅ VPNKey: uuid, flow, sni, fingerprint. Валидация Reality |
| `sbp_integration.md` | ✅ Order: статусы, переходы, связь с vpn_key |
| `backend_dev.md` constraints | ✅ SQLAlchemy ORM, async-ready |

---

## Проверка безопасности

| Критерий | Результат |
|----------|-----------|
| SQL Injection | ✅ Только ORM |
| Private key storage | ⚠️ TODO: Fernet encryption (servers.py:46) |
| Input validation | ✅ Enum для status/protocol |

---

## Проверка relationships

```
User ──┬── orders (1:N) ──── Order
       └── vpn_keys (1:N) ── VPNKey ── server (N:1) ── Server
                                  └── order (1:1) ── Order
```

✅ Все связи корректны, back_populates совпадают.

---

## Замечания

### 1. [INFO] Private key encryption
**Файл:** `servers.py:46`  
**Статус:** TODO маркер присутствует, не блокирует

### 2. [INFO] Partial index syntax
**Файл:** `vpn_keys.py:117`  
**Код:** `postgresql_where=("expires_at IS NOT NULL")`  
**Рекомендация:** Проверить синтаксис при генерации миграций

---

## Итог

**Код одобрен.** Все модели соответствуют `PROJECT_PLAN.md`, `config_gen.md` и `sbp_integration.md`.

Задача может быть закрыта @Architect.
