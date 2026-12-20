import asyncio
from pathlib import Path

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import MenuButtonWebApp
from conftest import FAKE_TOKEN, FakeTelegram
from pydantic import SecretStr
from sqlalchemy import URL

from app.bot import main as bot_main
from app.bot import texts
from app.config import Settings
from app.database import Sessions


def test_reports_missing_settings(capsys: pytest.CaptureFixture[str]) -> None:
    assert bot_main.main() == 1

    stderr = capsys.readouterr().err
    assert "bot_token" in stderr
    assert ".env.example" in stderr


def test_reports_unreachable_database(
    env_file: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD=x\nPOSTGRES_PORT=1\n")

    assert bot_main.main() == 1

    assert "scripts.dev_db start" in caplog.text


@pytest.mark.parametrize("interrupted", [False, True])
def test_publishes_commands_and_polls(
    database_url: URL,
    env_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    telegram: FakeTelegram,
    interrupted: bool,
) -> None:
    polled: list[str] = []

    async def fake_polling(self: Dispatcher, bot: Bot, **_: object) -> None:
        polled.append(bot.token)
        if interrupted:
            raise KeyboardInterrupt

    env_file.write_text(
        f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD={database_url.password}\n"
        f"POSTGRES_PORT={database_url.port}\nPOSTGRES_DB={database_url.database}\n"
    )
    monkeypatch.setattr(bot_main, "Bot", lambda token: Bot(token, session=telegram))
    monkeypatch.setattr(Dispatcher, "start_polling", fake_polling)

    assert bot_main.main() == 0

    assert polled == [FAKE_TOKEN]
    assert telegram.commands == list(texts.COMMANDS)
    assert telegram.menu_button is None


async def test_mini_app_gets_a_menu_button_and_the_bot_recovers(
    sessions: Sessions, bot: Bot, telegram: FakeTelegram, monkeypatch: pytest.MonkeyPatch
) -> None:
    started = asyncio.Event()
    attempts = 0

    async def fake_polling(self: Dispatcher, bot: Bot, **options: object) -> None:
        nonlocal attempts
        attempts += 1
        # The API process uses the same connection and handles its own signals.
        assert options == {"handle_signals": False, "close_bot_session": False}
        if attempts == 1:
            raise RuntimeError("network")
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(Dispatcher, "start_polling", fake_polling)
    monkeypatch.setattr(bot_main, "RETRY_SECONDS", 0)
    settings = Settings(bot_token=SecretStr(FAKE_TOKEN), WEB_APP_URL="https://uno.example.com")
    job = asyncio.create_task(bot_main.keep_receiving_updates(bot, sessions, settings))
    async with asyncio.timeout(3):
        await started.wait()
    job.cancel()

    assert isinstance(telegram.menu_button, MenuButtonWebApp)
    assert telegram.menu_button.web_app.url == "https://uno.example.com"
