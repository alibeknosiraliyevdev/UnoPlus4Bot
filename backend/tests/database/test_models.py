from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Base,
    Game,
    GameHistory,
    GamePlayer,
    GameResult,
    GameRoom,
    GameStatus,
    RoomInvitation,
    RoomMode,
    RoomStatus,
    User,
    UserAchievement,
    UserStatistics,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


async def save[T: Base](db: AsyncSession, row: T) -> T:
    db.add(row)
    await db.flush()
    return row


async def rejects(db: AsyncSession, constraint: str, row: Base) -> None:
    """Check that the named database constraint refuses the row."""
    with pytest.raises(IntegrityError, match=f'"{constraint}"'):
        async with db.begin_nested():
            db.add(row)


async def make_user(db: AsyncSession, telegram_id: int = 1) -> User:
    return await save(db, User(telegram_id=telegram_id, first_name="Ali"))


async def make_room(db: AsyncSession, owner: User, **values: Any) -> GameRoom:
    return await save(db, GameRoom(owner_id=owner.id, **{"mode": RoomMode.PRIVATE, **values}))


async def make_game(db: AsyncSession, room: GameRoom, **values: Any) -> Game:
    return await save(db, Game(room_id=room.id, **{"snapshot": {}, **values}))


async def test_user_accepts_64_bit_telegram_id_and_gets_timestamps(db: AsyncSession) -> None:
    user = await make_user(db, telegram_id=2**52)

    assert user.telegram_id == 2**52
    assert user.created_at.tzinfo is not None
    assert user.updated_at == user.created_at


async def test_updated_at_changes_on_update(db: AsyncSession) -> None:
    user = await save(db, User(telegram_id=1, first_name="Ali", updated_at=NOW))

    user.first_name = "Vali"
    await db.flush()

    assert user.updated_at > NOW


async def test_telegram_id_is_unique(db: AsyncSession) -> None:
    await make_user(db)

    await rejects(db, "uq_users_telegram_id", User(telegram_id=1, first_name="Vali"))


async def test_statistics_start_at_zero(db: AsyncSession) -> None:
    user = await make_user(db)
    stats = await save(db, UserStatistics(user_id=user.id))

    assert (stats.games_played, stats.wins, stats.total_score) == (0, 0, 0)


async def test_statistics_stay_consistent(db: AsyncSession) -> None:
    user = await make_user(db)

    await rejects(
        db, "ck_user_statistics_wins_range", UserStatistics(user_id=user.id, games_played=1, wins=2)
    )
    await rejects(
        db,
        "ck_user_statistics_total_score_not_negative",
        UserStatistics(user_id=user.id, total_score=-1),
    )


async def test_achievement_is_earned_once(db: AsyncSession) -> None:
    user = await make_user(db)
    await save(db, UserAchievement(user_id=user.id, code="first_win"))
    db.expunge_all()

    await rejects(db, "pk_user_achievements", UserAchievement(user_id=user.id, code="first_win"))


async def test_room_defaults(db: AsyncSession) -> None:
    room = await make_room(db, await make_user(db))

    assert room.status is RoomStatus.OPEN
    assert room.max_players == 10


@pytest.mark.parametrize("max_players", [2, 10])
async def test_room_accepts_player_limits(db: AsyncSession, max_players: int) -> None:
    await make_room(db, await make_user(db), max_players=max_players)


@pytest.mark.parametrize("max_players", [1, 11])
async def test_room_rejects_other_sizes(db: AsyncSession, max_players: int) -> None:
    owner = await make_user(db)

    await rejects(
        db,
        "ck_game_rooms_max_players_range",
        GameRoom(owner_id=owner.id, mode=RoomMode.PRIVATE, max_players=max_players),
    )


async def test_only_group_rooms_have_a_chat(db: AsyncSession) -> None:
    owner = await make_user(db)
    await make_room(db, owner, mode=RoomMode.GROUP, telegram_chat_id=-1001234567890)

    for mode, chat_id in [(RoomMode.GROUP, None), (RoomMode.PRIVATE, -1)]:
        await rejects(
            db,
            "ck_game_rooms_chat_only_for_group",
            GameRoom(owner_id=owner.id, mode=mode, telegram_chat_id=chat_id),
        )


async def test_database_rejects_unknown_status(db: AsyncSession) -> None:
    await make_room(db, await make_user(db))

    with pytest.raises(IntegrityError, match="ck_game_rooms_status"):
        await db.execute(text("UPDATE game_rooms SET status = 'broken'"))


async def test_invitation_code_is_unique(db: AsyncSession) -> None:
    room = await make_room(db, await make_user(db))
    await save(db, RoomInvitation(room_id=room.id, code="ABC123"))

    await rejects(db, "uq_room_invitations_code", RoomInvitation(room_id=room.id, code="ABC123"))


async def test_player_joins_a_room_once(db: AsyncSession) -> None:
    user = await make_user(db)
    room = await make_room(db, user)
    await save(db, GamePlayer(room_id=room.id, user_id=user.id, seat=0))
    db.expunge_all()

    await rejects(db, "pk_game_players", GamePlayer(room_id=room.id, user_id=user.id, seat=1))


async def test_seat_is_exclusive_until_its_player_leaves(db: AsyncSession) -> None:
    first, second = await make_user(db, 1), await make_user(db, 2)
    room = await make_room(db, first)
    player = await save(db, GamePlayer(room_id=room.id, user_id=first.id, seat=0))

    await rejects(
        db, "uq_game_players_taken_seat", GamePlayer(room_id=room.id, user_id=second.id, seat=0)
    )

    player.left_at = NOW
    await save(db, GamePlayer(room_id=room.id, user_id=second.id, seat=0))


@pytest.mark.parametrize("seat", [-1, 10])
async def test_seat_must_exist(db: AsyncSession, seat: int) -> None:
    user = await make_user(db)
    room = await make_room(db, user)

    await rejects(
        db, "ck_game_players_seat_range", GamePlayer(room_id=room.id, user_id=user.id, seat=seat)
    )


async def test_room_has_one_active_game(db: AsyncSession) -> None:
    room = await make_room(db, await make_user(db))
    game = await make_game(db, room, snapshot={"turn": 0})
    assert (game.status, game.snapshot_version) == (GameStatus.ACTIVE, 0)

    await rejects(db, "uq_games_active_room", Game(room_id=room.id, snapshot={}))

    game.status, game.finished_at = GameStatus.FINISHED, NOW
    await make_game(db, room)


async def test_finish_time_matches_status(db: AsyncSession) -> None:
    room = await make_room(db, await make_user(db))

    for status, finished_at in [(GameStatus.ACTIVE, NOW), (GameStatus.FINISHED, None)]:
        await rejects(
            db,
            "ck_games_finished_at_set",
            Game(room_id=room.id, snapshot={}, status=status, finished_at=finished_at),
        )


async def test_game_has_one_winner(db: AsyncSession) -> None:
    users = [await make_user(db, number) for number in (1, 2, 3)]
    game = await make_game(db, await make_room(db, users[0]))
    await save(db, GameResult(game_id=game.id, user_id=users[0].id, placement=1, score=50))
    # Players other than the winner may tie.
    await save(db, GameResult(game_id=game.id, user_id=users[1].id, placement=2))

    await rejects(
        db, "uq_game_results_winner", GameResult(game_id=game.id, user_id=users[2].id, placement=1)
    )
    await save(db, GameResult(game_id=game.id, user_id=users[2].id, placement=2))


async def test_history_is_ordered_and_keeps_payload(db: AsyncSession) -> None:
    user = await make_user(db)
    game = await make_game(db, await make_room(db, user))
    await save(db, GameHistory(game_id=game.id, sequence=0, event_type="started"))
    payload = {"card": {"color": "red", "value": 5}}
    event = GameHistory(
        game_id=game.id, sequence=1, user_id=user.id, event_type="played", payload=payload
    )
    await save(db, event)
    db.expunge_all()

    rows = (await db.scalars(select(GameHistory).order_by(GameHistory.sequence))).all()
    assert [(row.user_id, row.payload) for row in rows] == [(None, {}), (user.id, payload)]
    await rejects(
        db,
        "uq_game_history_game_id_sequence",
        GameHistory(game_id=game.id, sequence=1, event_type="played"),
    )


async def test_rows_need_existing_parents(db: AsyncSession) -> None:
    await rejects(db, "fk_games_room_id_game_rooms", Game(room_id=uuid4(), snapshot={}))


async def test_deleting_a_game_keeps_the_room(db: AsyncSession) -> None:
    user = await make_user(db)
    room = await make_room(db, user)
    game = await make_game(db, room)
    await save(db, GameResult(game_id=game.id, user_id=user.id, placement=1))
    await save(db, GameHistory(game_id=game.id, sequence=0, event_type="started"))

    await db.delete(game)
    await db.flush()

    for model, count in [(GameResult, 0), (GameHistory, 0), (GameRoom, 1)]:
        assert await db.scalar(select(func.count()).select_from(model)) == count
