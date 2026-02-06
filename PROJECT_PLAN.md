# PROJECT_PLAN.md — VPN Store Telegram Mini App

> **Автор:** Architect Agent  
> **Дата создания:** 2026-02-05  
> **Статус:** 🟡 Планирование

---

## 1. Обзор проекта

Система автоматизированной продажи и управления VPN-ключами через Telegram Mini App.

**Стек технологий:**
| Слой | Технология |
|------|------------|
| Backend API | FastAPI (Python 3.12+) |
| База данных | PostgreSQL 16 |
| Кэш/Сессии | Redis 7 |
| Frontend | React 18 + Tailwind CSS |
| VPN Core | Xray-core (VLESS + Reality) |
| **Платежи** | **Robokassa (СБП)** |
| Целевые клиенты | Koala Clash, Way2Tunnel |

---

## 2. Структура базы данных

### 2.1 Таблица `users` — Пользователи

```sql
CREATE TABLE users (
    id              BIGINT PRIMARY KEY,              -- Telegram user_id
    username        VARCHAR(64),                     -- @username (nullable)
    first_name      VARCHAR(128) NOT NULL,
    language_code   VARCHAR(8) DEFAULT 'ru',
    is_premium      BOOLEAN DEFAULT FALSE,           -- Telegram Premium
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_users_created ON users(created_at);
```

### 2.2 Таблица `vpn_keys` — VPN-ключи

```sql
CREATE TABLE vpn_keys (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- Параметры подключения
    server_address  VARCHAR(255) NOT NULL,           -- IP или домен сервера
    server_port     INTEGER NOT NULL DEFAULT 443,
    protocol        VARCHAR(16) NOT NULL DEFAULT 'vless',
    uuid            UUID NOT NULL,                   -- Client UUID для VLESS
    flow            VARCHAR(32) DEFAULT 'xtls-rprx-vision',
    
    -- Reality-specific
    public_key      VARCHAR(64) NOT NULL,            -- Reality public key
    short_id        VARCHAR(16),                     -- Reality short_id
    sni             VARCHAR(255) NOT NULL,           -- Server Name Indication
    fingerprint     VARCHAR(32) DEFAULT 'chrome',    -- TLS fingerprint
    
    -- Метаданные ключа
    name            VARCHAR(128) NOT NULL,           -- Читаемое имя (Device-1)
    traffic_limit   BIGINT,                          -- Лимит в байтах (NULL = безлимит)
    traffic_used    BIGINT DEFAULT 0,
    expires_at      TIMESTAMPTZ,                     -- NULL = бессрочный
    is_active       BOOLEAN DEFAULT TRUE,
    
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_vpn_keys_user ON vpn_keys(user_id);
CREATE INDEX idx_vpn_keys_active ON vpn_keys(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_vpn_keys_expires ON vpn_keys(expires_at) WHERE expires_at IS NOT NULL;
```

### 2.3 Таблица `orders` — Заказы/Платежи

```sql
CREATE TABLE orders (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         BIGINT NOT NULL REFERENCES users(id),
    vpn_key_id      UUID REFERENCES vpn_keys(id),
    
    -- Платёжная информация
    amount          DECIMAL(10, 2) NOT NULL,
    currency        VARCHAR(3) DEFAULT 'RUB',
    status          VARCHAR(32) DEFAULT 'pending',   -- pending, paid, failed, refunded
    
    -- Robokassa payment data
    robokassa_inv_id     INTEGER,                    -- InvId из Robokassa
    robokassa_op_key     VARCHAR(128),               -- Ключ операции
    sbp_qr_url           TEXT,                       -- URL для QR-кода СБП
    
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    paid_at         TIMESTAMPTZ
);

CREATE INDEX idx_orders_user ON orders(user_id);
CREATE INDEX idx_orders_status ON orders(status);
```

### 2.4 Таблица `servers` — VPN серверы

```sql
CREATE TABLE servers (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(64) NOT NULL,            -- "Frankfurt-1"
    address         VARCHAR(255) NOT NULL,           -- IP или домен
    port            INTEGER DEFAULT 443,
    
    -- Reality параметры (общие для сервера)
    public_key      VARCHAR(64) NOT NULL,
    private_key     VARCHAR(64) NOT NULL,            -- Хранить зашифрованным!
    short_ids       VARCHAR(256) NOT NULL,           -- JSON array
    sni             VARCHAR(255) NOT NULL,
    
    -- Мониторинг
    is_online       BOOLEAN DEFAULT TRUE,
    max_users       INTEGER DEFAULT 100,
    current_users   INTEGER DEFAULT 0,
    
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

### 2.5 ER-диаграмма

```mermaid
erDiagram
    users ||--o{ vpn_keys : "owns"
    users ||--o{ orders : "places"
    orders }o--|| vpn_keys : "purchases"
    servers ||--o{ vpn_keys : "hosts"
    
    users {
        bigint id PK "Telegram ID"
        varchar username
        varchar first_name
        boolean is_premium
    }
    
    vpn_keys {
        uuid id PK
        bigint user_id FK
        int server_id FK
        uuid uuid "VLESS UUID"
        varchar public_key
        bigint traffic_limit
        timestamptz expires_at
        boolean is_active
    }
    
    orders {
        uuid id PK
        bigint user_id FK
        uuid vpn_key_id FK
        decimal amount
        varchar status
    }
    
    servers {
        int id PK
        varchar address
        varchar public_key
        varchar private_key
        int max_users
    }
```

---

## 3. Этапы разработки

### Этап 1: Инфраструктура (2-3 дня)
- [ ] Настройка Docker Compose (PostgreSQL + Redis + Xray)
- [ ] Инициализация FastAPI проекта с async SQLAlchemy
- [ ] Миграции Alembic для схемы БД

### Этап 2: Backend API (4-5 дней)
- [ ] Авторизация через Telegram initData
- [ ] CRUD операции для vpn_keys
- [ ] Генерация конфигов для Koala Clash (YAML)
- [ ] Генерация Deep Links для Way2Tunnel

### Этап 3: Интеграция с Xray (3 дня)
- [ ] API для управления пользователями Xray
- [ ] Синхронизация traffic_used с панелью
- [ ] Webhook для обновления статуса ключей

### Этап 4: Frontend TMA (4-5 дней)
- [ ] Scaffold React + Vite + Tailwind
- [ ] Интеграция Telegram Web App SDK
- [ ] UI: Список ключей, создание, QR-код
- [ ] Экран оплаты (Telegram Stars)

### Этап 5: Тестирование и деплой (2 дня)
- [ ] Unit-тесты для генерации конфигов
- [ ] E2E тест покупки ключа
- [ ] Деплой на VPS (Docker Swarm / K3s)

---

## 4. API Эндпоинты (Черновик)

| Метод | Путь | Описание |
|-------|------|----------|
| `POST` | `/api/v1/auth/telegram` | Валидация initData |
| `GET` | `/api/v1/keys` | Список ключей пользователя |
| `POST` | `/api/v1/keys` | Создать новый ключ |
| `GET` | `/api/v1/keys/{id}/config` | Получить конфиг (YAML/JSON) |
| `GET` | `/api/v1/keys/{id}/deeplink` | Deep Link для импорта |
| `DELETE` | `/api/v1/keys/{id}` | Отозвать ключ |
| `POST` | `/api/v1/payments/create` | Создать счёт в Robokassa, получить QR |
| `GET` | `/api/v1/payments/{inv_id}/status` | Проверить статус оплаты |
| `POST` | `/api/v1/payments/webhook` | Webhook от Robokassa (ResultURL) |

---

## 5. Безопасность

> [!IMPORTANT]
> Все запросы к API должны содержать заголовок `X-Telegram-Init-Data` для валидации.

- **initData** проверяется через HMAC-SHA256 с Bot Token
- **private_key** серверов хранится в зашифрованном виде (Fernet)
- Rate limiting через Redis (100 req/min на пользователя)

---

## 6. Интеграция с Robokassa (СБП)

### 6.1 Flow оплаты

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant TMA as Mini App
    participant API as FastAPI
    participant RK as Robokassa

    U->>TMA: Нажимает "Купить"
    TMA->>API: POST /payments/create
    API->>RK: Создание счёта (InvoiceCreate)
    RK-->>API: InvId + QR URL
    API-->>TMA: QR-код / ссылка СБП
    TMA->>U: Показывает QR
    U->>RK: Оплата через банк
    RK->>API: POST /payments/webhook (ResultURL)
    API->>API: Проверка подписи, активация ключа
    API-->>RK: OK
    TMA->>API: GET /payments/{inv_id}/status
    API-->>TMA: status: paid
```

### 6.2 Параметры подписи

```python
# Формирование SignatureValue для создания счёта
import hashlib

def generate_signature(merchant_login: str, amount: float, inv_id: int, password1: str) -> str:
    """MD5(MerchantLogin:OutSum:InvId:Password1)"""
    raw = f"{merchant_login}:{amount:.2f}:{inv_id}:{password1}"
    return hashlib.md5(raw.encode()).hexdigest()

# Проверка подписи от Robokassa (ResultURL)
def verify_result_signature(out_sum: str, inv_id: str, signature: str, password2: str) -> bool:
    """MD5(OutSum:InvId:Password2)"""
    expected = hashlib.md5(f"{out_sum}:{inv_id}:{password2}".encode()).hexdigest()
    return signature.upper() == expected.upper()
```

### 6.3 Переменные окружения

```env
ROBOKASSA_LOGIN=your_merchant_login
ROBOKASSA_PASSWORD1=xxx          # Для создания счёта
ROBOKASSA_PASSWORD2=yyy          # Для проверки webhook
ROBOKASSA_TEST_MODE=true         # Тестовый режим
```

---

## 7. Следующие шаги

1. **Утверждение схемы БД** — требуется ваш review
2. Создание структуры директорий `backend/` и `frontend/`
3. Написание Docker Compose файла
