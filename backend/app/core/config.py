"""Application configuration via environment variables.

All runtime secrets and tunables are read from the environment. The default
profile targets a local SQLite installation so the CMS runs out of the box
without external infrastructure, while PostgreSQL can be enabled by setting
``POORIA_DB_URL`` to a ``postgresql+psycopg://`` URL.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: backend/../ -> repository root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    """Strongly-typed application settings.

    Environment variables are prefixed with ``POORIA_``. A ``.env`` file in the
    project root is loaded automatically for local development.
    """

    model_config = SettingsConfigDict(
        env_prefix="POORIA_",
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Runtime profile -------------------------------------------------
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    secret_key: str = Field(
        default="change-me-in-production-please-use-a-long-random-string",
        description="Cryptographic secret for session signing. MUST be overridden in production.",
    )
    app_name: str = "POORIA CMS"
    app_version: str = "0.1.0"

    # --- Database --------------------------------------------------------
    # If unset, a SQLite database at storage/pooria.db is used.
    database_url: str | None = None
    db_echo: bool = False
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_connect_args: str = ""

    # --- Security --------------------------------------------------------
    session_cookie_name: str = "pooria_session"
    session_max_age_seconds: int = 60 * 60 * 12  # 12 hours
    session_https_only: bool = False
    argon2_time_cost: int = 3
    argon2_memory_cost: int = 65536
    argon2_parallelism: int = 2

    # Rate limiting (in-memory token bucket per IP+route)
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60

    # --- File storage ----------------------------------------------------
    storage_root: str = Field(default=str(PROJECT_ROOT / "storage"))
    media_upload_max_bytes: int = 25 * 1024 * 1024  # 25 MiB
    allowed_upload_extensions: str = "jpg,jpeg,png,gif,webp,svg,pdf,txt,md,doc,docx,xls,xlsx,zip"

    # --- Localization ----------------------------------------------------
    default_locale: str = "en"
    default_timezone: str = "UTC"

    # --- CORS (API) ------------------------------------------------------
    cors_origins: str = ""

    # --- Installer -------------------------------------------------------
    # When True the system has not completed initial setup; the installer is
    # unlocked and admin creation is permitted.
    setup_completed: bool = False

    @field_validator("secret_key")
    @classmethod
    def _warn_insecure_secret(cls, v: str) -> str:
        if v.startswith("change-me"):
            # Allowed for dev/test; the bootstrap layer enforces production.
            pass
        return v

    @computed_field  # type: ignore[misc]
    @property
    def resolved_database_url(self) -> str:
        """Resolve the database URL, defaulting to local SQLite."""
        if self.database_url:
            return self.database_url
        db_path = Path(self.storage_root) / "pooria.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path}"

    @property
    def is_sqlite(self) -> bool:
        return self.resolved_database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.resolved_database_url.startswith("postgresql")

    @property
    def allowed_upload_ext_set(self) -> set[str]:
        return {
            e.strip().lower().lstrip(".")
            for e in self.allowed_upload_extensions.split(",")
            if e.strip()
        }

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


def _in_test_env() -> bool:
    return os.environ.get("POORIA_ENVIRONMENT") == "testing" or "PYTEST_CURRENT_TEST" in os.environ


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance.

    Tests can call :func:`reset_settings` to bust the cache after monkey
    patching environment variables.
    """
    return Settings()


def reset_settings() -> None:
    """Clear the settings cache (used by tests and installer)."""
    get_settings.cache_clear()
