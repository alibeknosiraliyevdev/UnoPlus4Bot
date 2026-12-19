import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import Sessions
from app.models import GamePlayer, GameRoom, RoomInvitation, RoomMode, RoomStatus
from app.services.errors import RoomError, RoomErrorCode
from app.services.rooms import (
    CODE_ALPHABET,
    CODE_LENGTH,
    join_room,
    open_group_room,
    open_private_room,
)
from services.test_users import register

CHAT = -1001234567890


async def refuses(db: AsyncSession, code: RoomErrorCode, user_id: int, invitation: str) -> None:
    with pytest.raises(RoomError) as caught:
        await join_room(db, user_id, invitation)
    assert caught.value.code is code


async def test_private_room_seats_its_owner(db: AsyncSession) -> None:
    owner = await register(db, 1)

    info = await open_private_room(db, owner.id)

    assert (info.room.mode, info.room.owner_id) == (RoomMode.PRIVATE, owner.id)
    assert info.player_count == 1
    assert len(info.code) == CODE_LENGTH
    assert set(info.code) <= set(CODE_ALPHABET)
    joined = await join_room(db, owner.id, info.code)
    assert (joined.is_new, joined.player_count) == (False, 1)


async def test_open_private_room_is_reused(db: AsyncSession) -> None:
    owner = await register(db, 1)
    first = await open_private_room(db, owner.id)
    await open_group_room(db, owner.id, CHAT)

    again = await open_private_room(db, owner.id)
    assert (again.room.id, again.code) == (first.room.id, first.code)

    first.room.status = RoomStatus.PLAYING
    await db.flush()
    assert (await open_private_room(db, owner.id)).room.id != first.room.id


async def test_group_shares_one_active_room(db: AsyncSession) -> None:
    first, second = await register(db, 1), await register(db, 2)
    info = await open_group_room(db, first.id, CHAT)
    assert (info.room.mode, info.room.telegram_chat_id) == (RoomMode.GROUP, CHAT)

    info.room.status = RoomStatus.PLAYING
    await db.flush()
    assert (await open_group_room(db, second.id, CHAT)).room.id == info.room.id
    assert (await open_group_room(db, second.id, CHAT - 1)).room.id != info.room.id

    info.room.status = RoomStatus.CLOSED
    await db.flush()
    reopened = await open_group_room(db, second.id, CHAT)
    assert (reopened.room.id != info.room.id, reopened.room.owner_id) == (True, second.id)


async def test_joining_takes_the_lowest_free_seat(db: AsyncSession) -> None:
    users = [await register(db, number) for number in range(4)]
    info = await open_private_room(db, users[0].id)
    for user in users[1:3]:
        await join_room(db, user.id, info.code)
    await db.execute(
        update(GamePlayer)
        .where(GamePlayer.user_id == users[1].id)
        .values(left_at=datetime.now(UTC))
    )

    # Codes are typed by people, so case and spaces do not matter.
    joined = await join_room(db, users[3].id, f" {info.code.lower()} ")
    assert (joined.is_new, joined.player_count) == (True, 3)
    returned = await join_room(db, users[1].id, info.code)
    assert (returned.is_new, returned.player_count) == (True, 4)

    rows = await db.execute(select(GamePlayer.user_id, GamePlayer.seat).order_by(GamePlayer.seat))
    order = [user_id for user_id, _ in rows]
    assert order == [users[0].id, users[3].id, users[2].id, users[1].id]


async def test_repeated_join_changes_nothing(db: AsyncSession) -> None:
    owner, guest = await register(db, 1), await register(db, 2)
    info = await open_private_room(db, owner.id)

    results = [await join_room(db, guest.id, info.code) for _ in range(2)]

    assert [(r.is_new, r.player_count) for r in results] == [(True, 2), (False, 2)]


async def test_join_is_refused(db: AsyncSession) -> None:
    owner, guest, late = [await register(db, number) for number in range(3)]
    info = await open_private_room(db, owner.id)
    info.room.max_players = 2
    await refuses(db, RoomErrorCode.NOT_FOUND, guest.id, "WRONG")
    await join_room(db, guest.id, info.code)
    await refuses(db, RoomErrorCode.FULL, late.id, info.code)

    info.room.status = RoomStatus.PLAYING
    await db.flush()
    await refuses(db, RoomErrorCode.PLAYING, late.id, info.code)
    assert not (await join_room(db, guest.id, info.code)).is_new  # members can come back

    info.room.status = RoomStatus.CLOSED
    await db.flush()
    await refuses(db, RoomErrorCode.CLOSED, guest.id, info.code)


async def test_expired_invitation_is_refused(db: AsyncSession) -> None:
    owner, guest = await register(db, 1), await register(db, 2)
    info = await open_private_room(db, owner.id)
    await db.execute(update(RoomInvitation).values(expires_at=datetime(2026, 1, 1, tzinfo=UTC)))

    await refuses(db, RoomErrorCode.NOT_FOUND, guest.id, info.code)


async def test_simultaneous_joins_cannot_overfill_a_room(committed_sessions: Sessions) -> None:
    async with committed_sessions.begin() as db:
        users = [await register(db, number) for number in range(8)]
        info = await open_private_room(db, users[0].id)
        info.room.max_players = 4

    async def join(user_id: int) -> bool:
        try:
            async with committed_sessions.begin() as db:
                return (await join_room(db, user_id, info.code)).is_new
        except RoomError as error:
            assert error.code is RoomErrorCode.FULL
            return False

    joined = await asyncio.gather(*(join(user.id) for user in users[1:]))

    assert sum(joined) == 3
    async with committed_sessions() as db:
        assert await db.scalar(select(func.count()).select_from(GamePlayer)) == 4


async def test_simultaneous_commands_open_one_room(committed_sessions: Sessions) -> None:
    async with committed_sessions.begin() as db:
        users = [await register(db, number) for number in range(5)]

    async def group(user_id: int) -> None:
        async with committed_sessions.begin() as db:
            await open_group_room(db, user_id, CHAT)

    async def private() -> None:
        async with committed_sessions.begin() as db:
            await open_private_room(db, users[0].id)

    await asyncio.gather(*(group(user.id) for user in users), *(private() for _ in range(5)))

    async with committed_sessions() as db:
        modes = (await db.scalars(select(GameRoom.mode).order_by(GameRoom.mode))).all()
    assert modes == [RoomMode.GROUP, RoomMode.PRIVATE]
