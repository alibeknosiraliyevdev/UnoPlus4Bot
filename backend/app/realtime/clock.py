"""Doing what must happen without anyone asking: ending turns and starting quick games.

Every API process runs a clock. Each change locks its room and checks the time again, so several
clocks do not disturb each other.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import partial
from typing import Never

from sqlalchemy.ext.asyncio import AsyncSession

from app.database import Sessions
from app.repositories import rooms as queries
from app.services.games import start_quick_game
from app.services.rooms import (
    MAX_ABSENCE,
    MAX_REPLAY_WAIT,
    MAX_ROOM_IDLE,
    close_idle_room,
    end_turn,
    remove_absent,
)

logger = logging.getLogger(__name__)

TICK_SECONDS = 1


async def run_clock(sessions: Sessions) -> Never:
    while True:
        try:
            await tick(sessions)
        except Exception as error:
            # Most likely the database is away for a moment.
            logger.warning("The clock could not read what is due: %s", type(error).__name__)
        await asyncio.sleep(TICK_SECONDS)


async def tick(sessions: Sessions) -> None:
    now = datetime.now(UTC)
    async with sessions() as db:
        games = await queries.find_expired_games(db, now)
        absent = await queries.find_absent_players(db, now - MAX_ABSENCE)
        due = await queries.find_due_quick_rooms(db, now)
        idle = await queries.find_idle_rooms(db, now - MAX_ROOM_IDLE, now - MAX_REPLAY_WAIT)

    jobs: list[Callable[[AsyncSession], Awaitable[None]]] = [
        *(partial(end_turn, game_id=game_id) for game_id in games),
        # Before starting games, so that nobody plays against someone who is gone.
        *(partial(remove_absent, room_id=p.room_id, user_id=p.user_id) for p in absent),
        *(partial(start_quick_game, room_id=room_id) for room_id in due),
        *(partial(close_idle_room, room_id=room_id) for room_id in idle),
    ]
    for job in jobs:
        try:
            async with sessions.begin() as db:
                await job(db)
        except Exception:
            # One broken game must not stop the others.
            logger.exception("The clock failed at one of its jobs")
