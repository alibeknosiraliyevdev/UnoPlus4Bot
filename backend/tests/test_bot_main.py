import pytest
from aiogram import Bot, Dispatcher
from conftest import FAKE_TOKEN

from app.bot import main as bot_main


def test_reports_missing_token(capsys: pytest.CaptureFixture[str]) -> None:
    assert bot_main.main() == 1

    stderr = capsys.readouterr().err
    assert "bot_token" in stderr
    assert ".env.example" in stderr


@pytest.mark.parametrize("interrupted", [False, True])
def test_polls_with_configured_token(monkeypatch: pytest.MonkeyPatch, interrupted: bool) -> None:
    tokens: list[str] = []

    async def fake_polling(self: Dispatcher, bot: Bot) -> None:
        tokens.append(bot.token)
        if interrupted:
            raise KeyboardInterrupt

    monkeypatch.setenv("BOT_TOKEN", FAKE_TOKEN)
    monkeypatch.setattr(Dispatcher, "start_polling", fake_polling)

    assert bot_main.main() == 0
    assert tokens == [FAKE_TOKEN]
