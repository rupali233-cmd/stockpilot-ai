"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_database_url(raw_url: str) -> str:
    """Resolve relative SQLite URLs against the project root directory."""
    prefix = "sqlite:///./"
    if raw_url.startswith(prefix):
        rel_path = raw_url[len(prefix):]
        return f"sqlite:///{(BASE_DIR / rel_path).as_posix()}"
    return raw_url


class Settings:
    """Centralized settings for StockPilot AI."""

    APP_NAME: str = "StockPilot AI"
    BRAND_NAME: str = "UrbanCart"
    DATABASE_URL: str = _resolve_database_url(
        os.getenv("DATABASE_URL", "sqlite:///./stockpilot.db")
    )

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY", "dev-only-jwt-secret-change-in-production"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))

    BACKEND_URL: str = os.getenv("BACKEND_URL", "http://localhost:8000")

    SEED_ADMIN_PASSWORD: str = os.getenv("SEED_ADMIN_PASSWORD", "urbancart-admin-demo")
    SEED_MANAGER_PASSWORD: str = os.getenv(
        "SEED_MANAGER_PASSWORD", "urbancart-manager-demo"
    )
    SEED_AGENT_API_KEY: str = os.getenv(
        "SEED_AGENT_API_KEY", "uc_agent_live_demo_key_2026"
    )
    SEED_AGENT_READER_KEY: str = os.getenv(
        "SEED_AGENT_READER_KEY", "uc_agent_readonly_key_2026"
    )


settings = Settings()
