from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.types import Chat, Message

from app.config import DatabaseSettings, Settings

FAKE_TOKEN = "123456:fake-token-for-tests"


class RecordingSession(BaseSession):
    """Records outgoing messages instead of calling Telegram."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[SendMessage] = []

    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[Any],
        timeout: int | None = None,  # noqa: ASYNC109 - signature set by aiogram
    ) -> Any:
        assert isinstance(method, SendMessage), f"unexpected API call: {method!r}"
        assert isinstance(method.chat_id, int)
        self.sent.append(method)
        return Message(
            message_id=len(self.sent),
            date=datetime.now(UTC),
            chat=Chat(id=method.chat_id, type="private"),
            text=method.text,
        )

    async def stream_content(self, *args: Any, **kwargs: Any) -> AsyncGenerator[bytes, None]:
        raise AssertionError("tests must not download files")
        yield b""

    async def close(self) -> None:
        pass


@pytest.fixture
def session() -> RecordingSession:
    return RecordingSession()


@pytest.fixture
def bot(session: RecordingSession) -> Bot:
    return Bot(token=FAKE_TOKEN, session=session)


@pytest.fixture(autouse=True)
def env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Keep every test away from the real `.env`; return the path read instead."""
    for name in ("BOT_TOKEN", "LOG_LEVEL", "POSTGRES_PASSWORD", "POSTGRES_PORT"):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / ".env"
    for settings in (Settings, DatabaseSettings):
        monkeypatch.setitem(settings.model_config, "env_file", path)
    return path
