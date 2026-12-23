"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = os.getenv("APP_HOST", "127.0.0.1")
    app_port: int = int(os.getenv("APP_PORT", "8000"))

    # Database
    db_backend: str = os.getenv("DB_BACKEND", "mysql").lower()
    mysql_host: str = os.getenv("MYSQL_HOST", "127.0.0.1")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user: str = os.getenv("MYSQL_USER", "root")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "")
    mysql_database: str = os.getenv("MYSQL_DATABASE", "hostel_complaints_db")
    sqlite_db_path: str = os.getenv(
        "SQLITE_DB_PATH", str(BASE_DIR / "db" / "hostel_complaints.db")
    )
    langgraph_checkpoint_db: str = os.getenv(
        "LANGGRAPH_CHECKPOINT_DB", str(BASE_DIR / "db" / "langgraph_checkpoints.db")
    )

    # JWT & Security
    jwt_secret_key: str = os.getenv(
        "JWT_SECRET_KEY", "dev-insecure-secret-change-in-production"
    )
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_access_token_expire_minutes: int = int(
        os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "720")
    )
    warden_invite_code: str = os.getenv("WARDEN_INVITE_CODE", "")
    webhook_secret: str = os.getenv("WEBHOOK_SECRET", "")

    # LLM
    llm_provider: str = os.getenv("LLM_PROVIDER", "gemini").lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Notifications
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_warden_chat_id: str = os.getenv("TELEGRAM_WARDEN_CHAT_ID", "")
    whatsapp_api_url: str = os.getenv("WHATSAPP_API_URL", "")
    whatsapp_api_token: str = os.getenv("WHATSAPP_API_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_warden_phone: str = os.getenv("WHATSAPP_WARDEN_PHONE", "")


def get_settings() -> Settings:
    """Return fresh settings reading current environment variables."""
    return Settings()
