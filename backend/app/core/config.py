"""
Application settings, loaded from environment variables / the .env file.

pydantic-settings reads values from the process environment and a local `.env`. Secrets never
live in code — only in `.env` (git-ignored). This object is imported wherever config is needed.
"""
from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Tells pydantic-settings to read from a .env file, ignore unknown keys, be case-insensitive.
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # ---- Application ----
    APP_NAME: str = "AI Privacy Enhancement Platform"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    # Log every SQL statement to the console. Off by default: it is slow and very noisy.
    SQL_ECHO: bool = False
    # Escape hatch for seeding when ENVIRONMENT=production. The seed script normally refuses to
    # run in production so it can never wipe a real database. On a demo deployment (e.g. Render's
    # free tier), the database is a fresh, throwaway one that is *meant* to be seeded, so set this
    # to true there. Leave it false anywhere holding real data.
    ALLOW_PRODUCTION_SEED: bool = False
    # The /api/meta/demo-accounts endpoint (which powers the one-click demo login cards) is hidden
    # outside development by default, so a real deployment never advertises account names and the
    # shared demo password. A public *demo* deployment, where those one-click logins are the whole
    # point and the accounts are synthetic with a documented password, sets this to true to expose
    # it. Leave it false anywhere with real users.
    EXPOSE_DEMO_ACCOUNTS: bool = False

    # ---- Database ----
    # Default keeps the app runnable with zero setup (SQLite file in the backend dir).
    # Point this at a PostgreSQL URL (e.g. Render/Neon/Supabase) for a persistent deployment.
    DATABASE_URL: str = "sqlite:///./privacy_platform.db"

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalise_postgres_scheme(cls, v: str) -> str:
        # Hosts (Render included) hand out PostgreSQL URLs as "postgres://" or "postgresql://"
        # with no driver. Two problems with those bare forms: SQLAlchemy 2.x rejects "postgres://"
        # outright, and a bare "postgresql://" defaults to the psycopg (v3) driver, which we don't
        # ship -- we ship psycopg2. So pin the driver explicitly to psycopg2, which works with the
        # provider's value as-is. URLs that already name a driver (e.g. postgresql+psycopg2://,
        # postgresql+asyncpg://) are left untouched.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg2://" + v[len(prefix):]
        return v

    # ---- Redis ----
    REDIS_URL: str = "redis://localhost:6379/0"

    # ---- Security ----
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Keys the HMAC used for Mode 2 pseudonymisation. Change in every real environment.
    PSEUDONYMISATION_SECRET: str = "dev-only-pseudonymisation-secret-change-me"

    # ---- CORS ----
    # Comma-separated string in .env; parsed to a list by the property below.
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # ---- PII detection ----
    SPACY_MODEL: str = "en_core_web_sm"
    # Load the spaCy model at app startup vs. lazily on first PII detection. The model is loaded
    # lazily either way (see services/pii_detection._get_nlp); this only controls whether startup
    # blocks to warm it. Off by default so cold starts (e.g. on a free host that spins down) come
    # up fast; the first record view then pays the one-time model-load cost instead.
    WARM_SPACY_ON_STARTUP: bool = False

    # ---- Email (Mode 2: "send release to an email address") ----
    # Any standard SMTP provider works (Gmail app password, Outlook, Mailtrap/Ethereal for testing).
    # Left blank by default: the /email endpoint then returns a clear "not configured" error
    # instead of silently pretending to send.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "AI Privacy Enhancement Platform"

    @property
    def smtp_configured(self) -> bool:
        """True once real SMTP credentials have been filled in (vs. the blank dev default)."""
        return bool(self.SMTP_HOST and self.SMTP_FROM_EMAIL)

    @property
    def cors_origins_list(self) -> list[str]:
        """Split the comma-separated CORS_ORIGINS string into a clean list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


# Single shared settings instance imported across the app.
settings = Settings()
