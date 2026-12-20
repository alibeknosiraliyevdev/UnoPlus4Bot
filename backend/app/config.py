"""Application settings, read from environment variables and `.env`."""

from pathlib import Path
from typing import Literal

from aiogram.utils.token import TokenValidationError, validate_token
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

# The repository root, so the working folder does not matter.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Settings shared by the bot and the API."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        # Validation errors get printed, and must not contain the token.
        hide_input_in_errors=True,
    )

    bot_token: SecretStr
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # Telegram ID of the person who receives complaints.
    admin_id: int | None = None

    @field_validator("admin_id", mode="before")
    @classmethod
    def _allow_no_admin(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("bot_token")
    @classmethod
    def _check_token_format(cls, value: SecretStr) -> SecretStr:
        try:
            validate_token(value.get_secret_value())
        except TokenValidationError:
            raise ValueError("not a valid Telegram bot token") from None
        return value


class ApiSettings(Settings):
    jwt_secret: SecretStr = Field(min_length=32)


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection. Separate, so that migrations need no bot token."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_prefix="POSTGRES_",
        extra="ignore",
        hide_input_in_errors=True,
    )

    host: str = "127.0.0.1"
    port: int = 5433
    user: str = "uno"
    password: SecretStr
    db: str = "uno"

    @property
    def url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.db,
        )
