"""WebSockets that send a player the state of their room or game after every change.

The client sends its session token as the first message, because a token in the address would end up
in logs. After that only the server speaks; actions go through the REST API. A refused connection is
closed with 4000 plus the HTTP status, and the error code as the reason.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import cast
from uuid import UUID

from aiogram import Bot
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import identify
from app.api.errors import room_error_status
from app.api.v1.games import describe_game
from app.api.v1.rooms import describe_room
from app.database import Sessions
from app.models import Game, RoomMode, RoomStatus
from app.realtime.changes import RoomChanges
from app.repositories.rooms import mark_seen
from app.services.auth import AuthError
from app.services.errors import RoomError, RoomErrorCode
from app.services.games import get_game
from app.services.rooms import get_room

router = APIRouter(prefix="/ws/v1")

SIGN_IN_SECONDS = 10
# Without changes the state is sent again after this time, so that the client notices a dead
# connection and nothing stays outdated for long.
REPEAT_SECONDS = 10

type FindRoom = Callable[[AsyncSession], Awaitable[UUID | None]]
type ReadState = Callable[[AsyncSession, int], Awaitable[BaseModel]]


class SignIn(BaseModel):
    token: str


@router.websocket("/rooms/{room_id}")
async def watch_room(websocket: WebSocket, room_id: UUID) -> None:
    bot = cast(Bot, websocket.app.state.bot)

    async def find_room(_: AsyncSession) -> UUID:
        return room_id

    async def read(db: AsyncSession, user_id: int) -> BaseModel:
        room = await get_room(db, room_id, user_id)
        if room.status is RoomStatus.CLOSED:
            raise RoomError(RoomErrorCode.CLOSED)
        if room.mode is RoomMode.QUICK and room.status is RoomStatus.OPEN:
            await mark_seen(db, room, user_id)
        return await describe_room(db, bot, room)

    await _serve(websocket, find_room, read)


@router.websocket("/games/{game_id}")
async def watch_game(websocket: WebSocket, game_id: UUID) -> None:
    async def find_room(db: AsyncSession) -> UUID | None:
        return await db.scalar(select(Game.room_id).where(Game.id == game_id))

    async def read(db: AsyncSession, user_id: int) -> BaseModel:
        return await describe_game(db, await get_game(db, game_id, user_id), user_id)

    await _serve(websocket, find_room, read)


async def _serve(websocket: WebSocket, find_room: FindRoom, read: ReadState) -> None:
    sessions = cast(Sessions, websocket.app.state.sessions)
    await websocket.accept()
    try:
        token = await _receive_token(websocket)
        async with sessions() as db:
            user = await identify(db, websocket.app.state.settings, token)
            room_id = await find_room(db)
        if room_id is None:
            raise RoomError(RoomErrorCode.GAME_NOT_FOUND)
        await _until_first(
            _wait_for_disconnect(websocket), _send_states(websocket, room_id, user.id, read)
        )
        await websocket.close()
    except AuthError:
        await websocket.close(4401, "unauthorized")
    except RoomError as error:
        await websocket.close(4000 + room_error_status(error), error.code.value)
    except WebSocketDisconnect:
        pass


async def _receive_token(websocket: WebSocket) -> str:
    try:
        async with asyncio.timeout(SIGN_IN_SECONDS):
            return SignIn.model_validate_json(await websocket.receive_text()).token
    except (TimeoutError, KeyError, ValidationError) as error:
        raise AuthError from error


async def _wait_for_disconnect(websocket: WebSocket) -> None:
    """Also return if the client says something, which it has no reason to do."""
    with contextlib.suppress(KeyError):
        await websocket.receive_text()


async def _send_states(websocket: WebSocket, room_id: UUID, user_id: int, read: ReadState) -> None:
    sessions = cast(Sessions, websocket.app.state.sessions)
    changes = cast(RoomChanges, websocket.app.state.changes)
    with changes.watch(room_id) as changed:
        while True:
            # Cleared before reading: a change during the reading causes another round.
            changed.clear()
            async with sessions.begin() as db:
                state = await read(db, user_id)
            await websocket.send_text(state.model_dump_json())
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(REPEAT_SECONDS):
                    await changed.wait()


async def _until_first(*jobs: Awaitable[None]) -> None:
    """Run jobs until one ends, then stop the others. Raises what the first one raised."""
    tasks = [asyncio.ensure_future(job) for job in jobs]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    for task in done:
        task.result()
