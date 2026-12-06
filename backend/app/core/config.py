"""Application configuration for the FleetParts demo (Milestone 4).

Configuration is centralized here and driven by environment variables (plus an
optional ``.env`` file). No production secrets are stored in source control;
local development uses clearly-labeled placeholders that are explicitly
REJECTED in production.

Safety guarantees
-----------------
- ``ENVIRONMENT=production`` refuses to start unless ``SECRET_KEY`` is set to a
  strong, non-placeholder value.
- The JWT signing algorithm is pinned to HS256.
- CORS origins are configurable and default to the local dev frontend.
"""

import os
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# Placeholder used ONLY in local development. Rejected when ENVIRONMENT=production.
DEV_ONLY_SECRET = "fleetparts-demo-dev-only-secret-not-for-production"


class Settings(BaseSettings):
    """Central application settings, validated on startup."""

    # ---- Core / environment ----
    APP_NAME: str = "FleetParts Operations Demo"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # ---- Auth / security ----
    # In development we fall back to DEV_ONLY_SECRET so the demo runs out of
    # the box; in production this MUST be overridden (see validator).
    SECRET_KEY: str = DEV_ONLY_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12

    # ---- Database ----
    DATABASE_URL: str = f"sqlite:///{os.path.join(_BASE_DIR, 'fleetparts.db')}"

    # ---- CORS ----
    # Backwards-compatible single origin.
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    CORS_ALLOW_CREDENTIALS: bool = True

    # ---- Automation layer (Milestone 3) ----
    EVENT_VERSION: int = 1
    EVENT_MAX_RETRIES: int = 3
    EVENT_RETRY_SCHEDULE: List[int] = [5, 15, 60]
    PROCESSOR_BATCH_SIZE: int = 25
    PROCESSOR_POLL_SECONDS: float = 2.0
    PROCESSOR_STALE_SECONDS: int = 120
    PROCESSOR_ENABLED: bool = True

    WEBHOOK_TIMEOUT_SECONDS: float = 5.0
    WEBHOOK_MAX_ATTEMPTS: int = 3

    # ---- Request / abuse protection (Phase 4) ----
    MAX_REQUEST_BODY_BYTES: int = 1_000_000
    LOGIN_RATE_LIMIT_PER_MINUTE: int = 20
    WEBHOOK_RATE_LIMIT_PER_MINUTE: int = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("ALGORITHM")
    @classmethod
    def _validate_algorithm(cls, v: str) -> str:
        if v != "HS256":
            raise ValueError("Only HS256 is supported for JWT signing")
        return v

    @field_validator("ENVIRONMENT")
    @classmethod
    def _normalize_environment(cls, v: str) -> str:
        return v.strip().lower()

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if self.ENVIRONMENT == "production":
            if not self.SECRET_KEY or self.SECRET_KEY == DEV_ONLY_SECRET:
                raise ValueError(
                    "SECRET_KEY must be overridden with a strong value in production"
                )
            if len(self.SECRET_KEY) < 32:
                raise ValueError("SECRET_KEY must be at least 32 characters in production")
            if self.DEBUG:
                raise ValueError("DEBUG must be false in production")
        return self

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    def cors_origins(self) -> List[str]:
        """Return the effective CORS origin list (deduplicated)."""
        origins = list(self.CORS_ORIGINS)
        if self.FRONTEND_ORIGIN and self.FRONTEND_ORIGIN not in origins:
            origins.append(self.FRONTEND_ORIGIN)
        return origins


settings = Settings()
