"""Application configuration loaded securely from environment variables and .env."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = PROJECT_ROOT / ".env"
PLACEHOLDER_API_KEY = "PASTE_YOUR_IGNAV_API_KEY_HERE"


class Settings(BaseSettings):
    """Runtime settings for the Airfare Price Index backend."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "India Real-Time Airfare Price Index (SIH26056)"
    app_version: str = "1.0.0"
    environment: str = "development"

    # External Ignav Flight Prices API configuration (never expose or log the key)
    ignav_api_key: str = Field(default="", repr=False)
    ignav_base_url: str = "https://ignav.com/api/fares/one-way"
    ignav_default_market: str = "IN"
    ignav_timeout_seconds: float = 20.0
    ignav_max_retries: int = 2

    # Database
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'airfare_index.db').as_posix()}"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def is_ignav_key_configured(self) -> bool:
        key = (self.ignav_api_key or "").strip()
        if not key:
            return False
        if key == PLACEHOLDER_API_KEY or key.startswith("PASTE_YOUR"):
            return False
        return True


def get_settings() -> Settings:
    """Return a freshly loaded Settings instance respecting current env overrides."""
    return Settings()


def configure_logging() -> logging.Logger:
    """Configure application logging without leaking sensitive headers or API keys."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    # Suppress verbose httpx/httpcore request header logs to prevent credential leakage
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    return logging.getLogger("airfare_index")
