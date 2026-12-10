"""Application settings loaded from environment / .env file."""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration in one place.

    Values come from environment variables first, then from `.env`.
    There is deliberately no default for SECRET_KEY: the app must fail
    loudly instead of starting with a guessable key.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- General ---
    APP_NAME: str = "Task Management API"
    ENV: str = "local"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg://postgres:CHANGE_ME@localhost:5433/task_manager"
    DB_ECHO: bool = False

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Render/Heroku beradigan URL'ni psycopg drayveriga moslaydi.

        Render `postgresql://...` (yoki eski `postgres://...`) beradi, SQLAlchemy
        esa drayverni aniq ko'rsatishni talab qiladi: `postgresql+psycopg://...`.
        """
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    # --- Security ---
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_MIN_LENGTH: int = 8


settings = Settings()
