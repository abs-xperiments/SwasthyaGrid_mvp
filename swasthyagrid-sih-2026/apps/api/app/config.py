"""Typed application configuration.

Secrets come only from the environment / repository-root `.env`; nothing is hardcoded.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# repo root = apps/api/app/config.py -> apps/api/app -> apps/api -> apps -> <root>
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Only the real .env is a config source. `.env.example` is a template with
    # empty values -- pydantic-settings gives later env_files precedence, so
    # including it here silently blanked real secrets.
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "SwasthyaGrid"

    database_url: str
    jwt_secret: str = Field(min_length=16)
    jwt_expiry_minutes: int = 720

    cors_origins: str = "http://localhost:3000"

    # DEMO_MODE keeps the platform fully operable on synthetic data with no
    # external integrations. It is the only supported mode for the SIH prototype.
    demo_mode: bool = True

    # On a hosted deployment there is often no shell to run migrations from.
    # With this on, the API applies migrations at startup and seeds the demo
    # district only if the database is empty. Off by default so it can never
    # surprise a local developer.
    auto_init_demo: bool = False

    @field_validator("database_url")
    @classmethod
    def _normalise_driver(cls, v: str) -> str:
        # SQLAlchemy needs an explicit psycopg3 driver; Neon hands out bare postgresql://
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg://", 1)
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+psycopg://", 1)
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
