from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _as_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must be an integer") from exc


@dataclass(frozen=True, slots=True)
class Settings:
    company_name: str = os.getenv("COMPANY_NAME", "JanCoffeWorld")
    app_env: str = os.getenv("APP_ENV", "development")
    storefront_url: str = os.getenv("STOREFRONT_URL", "http://localhost:3000")
    timezone: str = os.getenv("TZ", "Europe/Moscow")
    database_url: str = os.getenv(
        "DATABASE_URL", "sqlite+aiosqlite:////data/jancoffeeworld.db"
    )
    secret_key: str = os.getenv("SECRET_KEY", "")
    access_token_expire_minutes: int = _as_int("ACCESS_TOKEN_EXPIRE_MINUTES", 15)
    refresh_token_expire_days: int = _as_int("REFRESH_TOKEN_EXPIRE_DAYS", 30)
    refresh_cookie_name: str = os.getenv("REFRESH_COOKIE_NAME", "jcw_refresh")
    refresh_cookie_secure: bool = _as_bool("REFRESH_COOKIE_SECURE", False)
    cors_origins: tuple[str, ...] = tuple(
        item.strip()
        for item in os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://localhost:4173"
        ).split(",")
        if item.strip()
    )
    media_dir: Path = Path(os.getenv("MEDIA_DIR", "/data/media"))
    max_upload_bytes: int = _as_int("MAX_UPLOAD_BYTES", 10 * 1024 * 1024)
    max_image_pixels: int = _as_int("MAX_IMAGE_PIXELS", 40_000_000)
    yookassa_shop_id: str = os.getenv("YOOKASSA_SHOP_ID", "")
    yookassa_secret_key: str = os.getenv("YOOKASSA_SECRET_KEY", "")
    yookassa_return_url: str = os.getenv(
        "YOOKASSA_RETURN_URL", "http://localhost:3000/oplata/vozvrat"
    )
    yookassa_api_url: str = os.getenv(
        "YOOKASSA_API_URL", "https://api.yookassa.ru/v3"
    )
    yookassa_sandbox: bool = _as_bool("YOOKASSA_SANDBOX", True)
    yookassa_tax_system_code: int | None = (
        _as_int("YOOKASSA_TAX_SYSTEM_CODE", 0) or None
    )
    cdek_client_id: str = os.getenv("CDEK_CLIENT_ID", "")
    cdek_client_secret: str = os.getenv("CDEK_CLIENT_SECRET", "")
    cdek_api_url: str = os.getenv("CDEK_API_URL", "https://api.edu.cdek.ru/v2")
    cdek_developer_key: str = os.getenv("CDEK_DEVELOPER_KEY", "")
    dellin_app_key: str = os.getenv("DELLIN_APP_KEY", "")
    dellin_api_url: str = os.getenv("DELLIN_API_URL", "https://api.dellin.ru")
    dadata_api_key: str = os.getenv("DADATA_API_KEY", "")
    dadata_api_url: str = os.getenv(
        "DADATA_API_URL", "https://suggestions.dadata.ru/suggestions/api/4_1/rs"
    )
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = _as_int("SMTP_PORT", 587)
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "")
    smtp_starttls: bool = _as_bool("SMTP_STARTTLS", True)
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_manager_chat_id: str = os.getenv("TELEGRAM_MANAGER_CHAT_ID", "")
    outbox_poll_seconds: int = _as_int("OUTBOX_POLL_SECONDS", 10)
    online_reservation_minutes: int = _as_int("ONLINE_RESERVATION_MINUTES", 30)
    invoice_reservation_business_days: int = _as_int(
        "INVOICE_RESERVATION_BUSINESS_DAYS", 5
    )
    max_login_attempts: int = _as_int("MAX_LOGIN_ATTEMPTS", 5)
    login_lock_minutes: int = _as_int("LOGIN_LOCK_MINUTES", 15)
    rate_limit_per_minute: int = _as_int("RATE_LIMIT_PER_MINUTE", 60)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def validate(self) -> None:
        if self.is_production:
            if len(self.secret_key) < 32 or self.secret_key.startswith("replace-"):
                raise RuntimeError("SECRET_KEY must be a random value of at least 32 characters")
            if not self.refresh_cookie_secure:
                raise RuntimeError("REFRESH_COOKIE_SECURE must be true in production")
            if "*" in self.cors_origins:
                raise RuntimeError("Wildcard CORS is forbidden in production")
        if self.access_token_expire_minutes < 1:
            raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive")
        if self.refresh_token_expire_days < 1:
            raise RuntimeError("REFRESH_TOKEN_EXPIRE_DAYS must be positive")


settings = Settings()
