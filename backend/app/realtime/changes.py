"""Learning that a room changed, whichever process changed it.

Services announce the ID of a changed room through PostgreSQL. Here every API process listens, and
wakes the connections of that room. They then read the new state themselves.
"""

import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Never
from uuid import UUID

import asyncpg
from sqlalchemy import URL

from app.repositories.rooms import CHANGES_CHANNEL

logger = logging.getLogger(__name__)

CHECK_SECONDS = 5
RETRY_SECONDS = 1


class RoomChanges:
    def __init__(self) -> None:
        self._watchers: dict[UUID, set[asyncio.Event]] = {}

    @contextmanager
    def watch(self, room_id: UUID) -> Iterator[asyncio.Event]:
        """An event that is set whenever the room changes."""
        changed = asyncio.Event()
        watchers = self._watchers.setdefault(room_id, set())
        watchers.add(changed)
        try:
            yield changed
        finally:
            watchers.remove(changed)
            if not watchers:
                del self._watchers[room_id]

    async def listen(self, url: URL) -> Never:
        """Receive announcements forever, reconnecting when the database goes away."""
        dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
        while True:
            try:
                await self._listen_once(dsn)
            except (OSError, asyncpg.PostgresError, asyncpg.InterfaceError) as error:
                # Only the type: the message could contain connection details.
                logger.warning("Not receiving room changes: %s", type(error).__name__)
            await asyncio.sleep(RETRY_SECONDS)

    async def _listen_once(self, dsn: str) -> Never:
        connection = await asyncpg.connect(dsn, timeout=CHECK_SECONDS)
        try:
            await connection.add_listener(CHANGES_CHANNEL, self._receive)
            # Announcements made while disconnected are lost.
            for room_id in self._watchers:
                self._wake(room_id)
            while True:
                await asyncio.sleep(CHECK_SECONDS)
                await connection.execute("SELECT 1", timeout=CHECK_SECONDS)
        finally:
            connection.terminate()

    def _receive(self, _connection: Any, _pid: int, _channel: str, payload: str) -> None:
        self._wake(UUID(payload))

    def _wake(self, room_id: UUID) -> None:
        for changed in self._watchers.get(room_id, ()):
            changed.set()
