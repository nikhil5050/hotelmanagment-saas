from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ../.env.local is written by `neon init`/`neon deploy` (DATABASE_URL, DATABASE_URL_UNPOOLED); backend/.env overrides it
    model_config = SettingsConfigDict(env_file=("../.env.local", ".env"), extra="ignore")

    APP_ENV: str = "development"  # development | production | test
    DATABASE_URL: str = "sqlite:///./dev.db"
    DATABASE_URL_UNPOOLED: str = ""  # Neon direct (non-PgBouncer) URL, used for migrations
    JWT_SECRET_KEY: str = "dev-access-secret-change-me-0123456789"
    JWT_REFRESH_SECRET_KEY: str = "dev-refresh-secret-change-me-0123456789"
    BCRYPT_ROUNDS: int = 12
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 14
    PASSWORD_RESET_MINUTES: int = 30
    FRONTEND_URL: str = "http://localhost:3000"
    ADMIN_FRONTEND_URL: str = "http://localhost:3000"
    EXTRA_CORS_ORIGINS: str = ""
    COOKIE_DOMAIN: str = ""  # e.g. .yourproduct.in so app./admin. subdomains can reach api.
    IMAGEKIT_PUBLIC_KEY: str = ""
    IMAGEKIT_PRIVATE_KEY: str = ""
    IMAGEKIT_URL_ENDPOINT: str = ""
    SENTRY_DSN: str = ""
    TRIAL_DAYS: int = 14  # 0 => new restaurants start with no access until admin activates
    LOGIN_RATE_LIMIT: int = 10  # attempts per window per ip+identifier
    LOGIN_RATE_WINDOW_SECONDS: int = 300
    MAX_UPLOAD_BYTES: int = 2 * 1024 * 1024
    # outgoing email (Gmail: smtp.gmail.com / 587 / App Password)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    # shown to restaurant owners on the Subscription page (manual payment only)
    PAYMENT_UPI_ID: str = ""
    PAYMENT_BANK_DETAILS: str = ""
    ADMIN_CONTACT: str = ""

    @field_validator("DATABASE_URL", "DATABASE_URL_UNPOOLED")
    @classmethod
    def _normalize_db(cls, v: str) -> str:
        # Railway/Heroku style URLs -> SQLAlchemy psycopg3 driver
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def cors_origins(self) -> list[str]:
        origins = {self.FRONTEND_URL, self.ADMIN_FRONTEND_URL}
        origins.update(o.strip() for o in self.EXTRA_CORS_ORIGINS.split(",") if o.strip())
        return sorted(o.rstrip("/") for o in origins if o)

    def validate_production(self) -> None:
        if not self.is_production:
            return
        if "change-me" in self.JWT_SECRET_KEY or self.JWT_SECRET_KEY.startswith("dev-"):
            raise RuntimeError("JWT_SECRET_KEY must be set to a strong secret in production")
        if "change-me" in self.JWT_REFRESH_SECRET_KEY or self.JWT_REFRESH_SECRET_KEY.startswith("dev-"):
            raise RuntimeError("JWT_REFRESH_SECRET_KEY must be set to a strong secret in production")
        if self.DATABASE_URL.startswith("sqlite"):
            raise RuntimeError("DATABASE_URL must point to PostgreSQL in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
