"""
FastAPI application entry point.
VPN Store Telegram Mini App API.
"""

import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Импорты твоих роутеров
from app.api.v1.auth import router as auth_router
from app.api.v1.keys import router as keys_router
from app.api.v1.payments import router as payments_router
from app.core.config import settings

# Путь к статике (frontend build)
STATIC_DIR = Path(__file__).parent.parent / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    """События при запуске и остановке приложения."""
    print("🚀 VPN Store API starting...")
    yield
    print("👋 VPN Store API shutting down...")

app = FastAPI(
    title="VPN Store API",
    description="Backend API for VPN Store Telegram Mini App",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    redirect_slashes=False,  # Disable 307 redirects
)

# НАСТРОЙКА CORS: Разрешаем все origins для разработки
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем маршруты API
app.include_router(auth_router, prefix="/api/v1")
app.include_router(keys_router, prefix="/api/v1")
app.include_router(payments_router, prefix="/api/v1")

@app.get("/health")
async def health():
    """Технический эндпоинт для Docker."""
    return {"status": "healthy"}

# Раздача статики (frontend)
if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        """Serve SPA - all non-API routes return index.html"""
        file_path = STATIC_DIR / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(STATIC_DIR / "index.html")
else:
    @app.get("/")
    async def root():
        """Проверка работоспособности."""
        return {
            "status": "ok",
            "app": "VPN Store API",
            "version": "1.0.0"
        }