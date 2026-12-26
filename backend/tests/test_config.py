from pathlib import Path

import pytest
from conftest import FAKE_TOKEN
from pydantic import ValidationError

from app.config import ENV_FILE, ApiSettings, DatabaseSettings, Settings


def test_env_file_is_in_repository_root() -> None:
    assert ENV_FILE.with_name(".env.example").is_file()


def test_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = Settings()

    assert settings.bot_token.get_secret_value() == FAKE_TOKEN
    assert settings.log_level == "DEBUG"


def test_reads_env_file_and_defaults_log_level(env_file: Path) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nOTHER=1\n", encoding="utf-8")

    settings = Settings()

    assert settings.bot_token.get_secret_value() == FAKE_TOKEN
    assert settings.log_level == "INFO"


@pytest.mark.parametrize(("value", "admin"), [("", None), ("123456789", 123456789)])
def test_admin_is_optional(monkeypatch: pytest.MonkeyPatch, value: str, admin: int | None) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    assert Settings().admin_id is None

    monkeypatch.setenv("ADMIN_ID", value)

    assert Settings().admin_id == admin


def test_token_is_required() -> None:
    with pytest.raises(ValidationError, match="bot_token"):
        Settings()


@pytest.mark.parametrize("token", ["", "no-colon-secret", "abc:secret", "123: secret"])
def test_rejects_malformed_token(monkeypatch: pytest.MonkeyPatch, token: str) -> None:
    monkeypatch.setenv("BOT_TOKEN", token)

    with pytest.raises(ValidationError, match="not a valid Telegram bot token") as caught:
        Settings()

    assert "secret" not in str(caught.value)


def test_rejects_unknown_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError, match="log_level"):
        Settings()


def test_repr_hides_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)

    assert FAKE_TOKEN not in repr(Settings())


def test_database_url_needs_only_a_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word")

    url = DatabaseSettings().url

    assert url.password == "p@ss/word"
    assert str(url) == "postgresql+asyncpg://uno:***@127.0.0.1:5433/uno"


def test_hosting_gives_one_database_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://me:p%40ss@db.internal:5432/railway")

    settings = DatabaseSettings()

    assert str(settings.url) == "postgresql+asyncpg://me:***@db.internal:5432/railway"
    assert settings.url.password == "p@ss"
    assert "p%40ss" not in repr(settings)


@pytest.mark.parametrize(
    ("name", "value", "url"),
    [
        ("WEB_APP_URL", "", None),
        ("WEB_APP_URL", "https://uno.example.com/", "https://uno.example.com/"),
        ("RAILWAY_PUBLIC_DOMAIN", "uno.up.railway.app", "https://uno.up.railway.app"),
    ],
)
def test_mini_app_address(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str, url: str | None
) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv(name, value)

    assert Settings().web_app_url == url


def test_mini_app_address_must_be_secure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("WEB_APP_URL", "http://uno.example.com")

    with pytest.raises(ValidationError, match="only https"):
        Settings()


def test_database_password_is_required() -> None:
    with pytest.raises(ValidationError, match="password"):
        DatabaseSettings()


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("wss://uno.livekit.cloud", "wss://uno.livekit.cloud"),
        (" https://uno.livekit.cloud/ ", "wss://uno.livekit.cloud"),
        ("uno.livekit.cloud", "wss://uno.livekit.cloud"),
    ],
)
def test_voice_chat_needs_all_of_its_settings(
    monkeypatch: pytest.MonkeyPatch, address: str, expected: str
) -> None:
    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    monkeypatch.setenv("LIVEKIT_URL", address)
    monkeypatch.setenv("LIVEKIT_API_KEY", "key\n")
    assert ApiSettings().voice_server is None

    monkeypatch.setenv("LIVEKIT_API_SECRET", ' "secret"')

    server = ApiSettings().voice_server
    assert server and (server.url, server.key, server.secret) == (expected, "key", "secret")
    assert "secret" not in repr(server)
