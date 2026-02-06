# VPN Store Telegram Mini App

Telegram Mini App для продажи VPN-ключей с оплатой через Robokassa/SBP.

## Tech Stack

- **Backend:** FastAPI, SQLAlchemy, PostgreSQL, Redis
- **Frontend:** React, TypeScript, Vite, Telegram SDK
- **Auth:** Telegram initData (HMAC-SHA256) + JWT
- **Payments:** Robokassa + SBP

## Setup

### Local Development

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

### Environment Variables

Copy `.env.example` to `.env` and fill in values.

## Deploy

Configured for [Render.com](https://render.com) — see `render.yaml`.
