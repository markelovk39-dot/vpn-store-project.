# backend/app/core/auth.py
"""
Telegram initData validation service.
Implements HMAC-SHA256 verification as per Telegram documentation:
https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app

Security features:
- HMAC-SHA256 signature verification
- auth_date expiration check (prevents replay attacks)
- Strict data parsing
"""

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, unquote

from app.core.config import settings


@dataclass
class TelegramUser:
    """Parsed Telegram user data from initData."""
    id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: str = "ru"
    is_premium: bool = False
    photo_url: Optional[str] = None


@dataclass
class InitDataResult:
    """Result of initData validation."""
    is_valid: bool
    user: Optional[TelegramUser] = None
    auth_date: Optional[int] = None
    error: Optional[str] = None


class TelegramAuthService:
    """
    Service for validating Telegram Mini App initData.
    
    Algorithm (from Telegram docs):
    1. Parse initData as URL query string
    2. Sort all key=value pairs alphabetically (except 'hash')
    3. Join with newline: "auth_date=xxx\nquery_id=xxx\nuser=xxx"
    4. Create HMAC-SHA256:
       - secret_key = HMAC-SHA256(bot_token, "WebAppData")
       - hash = HMAC-SHA256(data_check_string, secret_key)
    5. Compare with provided hash
    """

    def __init__(self, bot_token: str, expire_seconds: int = 86400):
        """
        Initialize auth service.
        
        Args:
            bot_token: Telegram Bot Token from BotFather
            expire_seconds: Max age of auth_date (default: 24 hours)
        """
        self.bot_token = bot_token
        self.expire_seconds = expire_seconds
        # Pre-compute secret key: HMAC-SHA256("WebAppData", bot_token)
        self._secret_key = hmac.new(
            key=b"WebAppData",
            msg=bot_token.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()

    def validate(self, init_data: str) -> InitDataResult:
        """
        Validate Telegram initData string.
        
        Args:
            init_data: Raw initData from Telegram.WebApp.initData
            
        Returns:
            InitDataResult with validation status, user data, and any errors
        """
        try:
            # Parse query string
            parsed = parse_qs(init_data, keep_blank_values=True)
            
            # Extract hash
            hash_value = parsed.get("hash", [None])[0]
            if not hash_value:
                return InitDataResult(is_valid=False, error="Missing hash parameter")
            
            # Extract auth_date
            auth_date_str = parsed.get("auth_date", [None])[0]
            if not auth_date_str:
                return InitDataResult(is_valid=False, error="Missing auth_date parameter")
            
            try:
                auth_date = int(auth_date_str)
            except ValueError:
                return InitDataResult(is_valid=False, error="Invalid auth_date format")
            
            # Check expiration
            if not self._check_auth_date(auth_date):
                return InitDataResult(
                    is_valid=False, 
                    auth_date=auth_date,
                    error=f"initData expired (older than {self.expire_seconds} seconds)"
                )
            
            # Build data check string (sorted, excluding hash)
            data_check_string = self._build_data_check_string(parsed)
            
            # Compute expected hash
            expected_hash = hmac.new(
                key=self._secret_key,
                msg=data_check_string.encode("utf-8"),
                digestmod=hashlib.sha256
            ).hexdigest()
            
            # Constant-time comparison to prevent timing attacks
            if not hmac.compare_digest(expected_hash, hash_value):
                return InitDataResult(is_valid=False, error="Invalid hash signature")
            
            # Parse user data
            user = self._parse_user(parsed)
            if not user:
                return InitDataResult(is_valid=False, error="Missing or invalid user data")
            
            return InitDataResult(
                is_valid=True,
                user=user,
                auth_date=auth_date
            )
            
        except Exception as e:
            return InitDataResult(is_valid=False, error=f"Validation error: {str(e)}")

    def _check_auth_date(self, auth_date: int) -> bool:
        """Check if auth_date is not expired."""
        current_time = int(time.time())
        return (current_time - auth_date) <= self.expire_seconds

    def _build_data_check_string(self, parsed: dict) -> str:
        """
        Build data-check-string for HMAC verification.
        Sort all params alphabetically, exclude 'hash', join with newline.
        """
        items = []
        for key, values in parsed.items():
            if key == "hash":
                continue
            # Use first value, unquote it
            value = values[0] if values else ""
            items.append(f"{key}={value}")
        
        # Sort alphabetically by key
        items.sort()
        return "\n".join(items)

    def _parse_user(self, parsed: dict) -> Optional[TelegramUser]:
        """Parse user JSON from initData."""
        user_json = parsed.get("user", [None])[0]
        if not user_json:
            return None
        
        try:
            # User data is URL-encoded JSON
            user_data = json.loads(unquote(user_json))
            return TelegramUser(
                id=user_data["id"],
                first_name=user_data.get("first_name", "User"),
                last_name=user_data.get("last_name"),
                username=user_data.get("username"),
                language_code=user_data.get("language_code", "ru"),
                is_premium=user_data.get("is_premium", False),
                photo_url=user_data.get("photo_url"),
            )
        except (json.JSONDecodeError, KeyError):
            return None


# Global instance with settings
telegram_auth = TelegramAuthService(
    bot_token=settings.telegram_bot_token,
    expire_seconds=settings.init_data_expire_seconds
)
