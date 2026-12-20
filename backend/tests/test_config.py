from pathlib import Path

import pytest
from conftest import FAKE_TOKEN
from pydantic import ValidationError

from app.config import ENV_FILE, DatabaseSettings, Settings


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


def test_database_password_is_required() -> None:
    with pytest.raises(ValidationError, match="password"):
        DatabaseSettings()
