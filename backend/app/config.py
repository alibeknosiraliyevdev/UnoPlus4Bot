"""Application settings, read from environment variables and `.env`."""

import logging
import re
from pathlib import Path
from typing import Literal, Self

from aiogram.utils.token import TokenValidationError, validate_token
from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

from app.services.livekit import VoiceServer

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
    # Public HTTPS address of the Mini App. Railway announces its own domain.
    web_app_url: str | None = Field(
        None, validation_alias=AliasChoices("WEB_APP_URL", "RAILWAY_PUBLIC_DOMAIN")
    )

    def configure_logging(self) -> None:
        logging.basicConfig(
            level=self.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
        )

    @field_validator("admin_id", mode="before")
    @classmethod
    def _allow_no_admin(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("web_app_url")
    @classmethod
    def _complete_address(cls, value: str | None) -> str | None:
        if not value:
            return None
        address = value if "://" in value else f"https://{value}"
        if not address.startswith("https://"):
            raise ValueError("Telegram opens only https:// addresses")
        return address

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
    # Also receive the bot's updates, so that one process is enough. Only one process may do so.
    run_bot: bool = False
    # A LiveKit project for voice chat. Without all three there is no voice chat.
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: SecretStr = SecretStr("")
    # Encrypts the daily backup the admin gets. Without it there are no backups.
    backup_password: SecretStr = SecretStr("")

    @property
    def voice_server(self) -> VoiceServer | None:
        around = " \t\r\n\"'"  # what gets copied along with a value
        address = self.livekit_url.strip(around).rstrip("/")
        key = self.livekit_api_key.strip(around)
        secret = self.livekit_api_secret.get_secret_value().strip(around)
        if not (address and key and secret):
            return None
        # LiveKit shows the address as wss://, but https:// or no beginning at all works too.
        if "://" not in address:
            address = f"wss://{address}"
        return VoiceServer(re.sub("^http", "ws", address), key, secret)


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection. Separate, so that migrations need no bot token.

    Hosting services give one address in DATABASE_URL, which then replaces the other values.
    """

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
    password: SecretStr | None = None
    db: str = "uno"
    database_url: SecretStr | None = Field(None, validation_alias="DATABASE_URL")

    @model_validator(mode="after")
    def _require_password(self) -> Self:
        if self.password is None and self.database_url is None:
            raise ValueError("set POSTGRES_PASSWORD to the database password, or DATABASE_URL")
        return self

    @property
    def url(self) -> URL:
        if self.database_url:
            address = make_url(self.database_url.get_secret_value())
            return address.set(drivername="postgresql+asyncpg")
        assert self.password
        return URL.create(
            "postgresql+asyncpg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.db,
        )
