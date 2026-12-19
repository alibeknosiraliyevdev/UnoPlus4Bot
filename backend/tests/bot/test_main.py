from pathlib import Path

import pytest
from aiogram import Bot, Dispatcher
from conftest import FAKE_TOKEN, FakeTelegram
from sqlalchemy import URL

from app.bot import main as bot_main
from app.bot import texts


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

    async def fake_polling(self: Dispatcher, bot: Bot) -> None:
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
