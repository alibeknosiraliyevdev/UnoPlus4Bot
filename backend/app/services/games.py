"""Playing games.

PostgreSQL holds the state of every game. Each function locks the game's room first, so actions on
one game are applied one at a time.
"""

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.game_engine import MIN_PLAYERS, TURN_SECONDS, Event, Phase, UnoGame
from app.models import (
    Game,
    GameHistory,
    GameResult,
    GameRoom,
    GameStatus,
    RoomStatus,
    UserStatistics,
)
from app.repositories import rooms as queries
from app.services.errors import RoomError, RoomErrorCode

type Action = Callable[[UnoGame], list[Event]]


@dataclass(frozen=True, slots=True)
class GameState:
    game: Game
    engine: UnoGame


async def start_game(db: AsyncSession, room_id: UUID, user_id: int) -> GameState:
    room = await queries.lock_room(db, room_id)
    players = [user.id for _, user in await queries.get_members(db, room)] if room else []
    if room is None or user_id not in players:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    if room.owner_id != user_id:
        raise RoomError(RoomErrorCode.NOT_OWNER)
    if room.status is not RoomStatus.OPEN:
        raise RoomError(RoomErrorCode.PLAYING)
    if len(players) < MIN_PLAYERS:
        raise RoomError(RoomErrorCode.NOT_ENOUGH_PLAYERS)

    engine, events = UnoGame.start(players)
    game = Game(room_id=room.id, snapshot=engine.to_dict(), decision_deadline=_new_deadline())
    room.status = RoomStatus.PLAYING
    db.add(game)
    await db.flush()
    _log(db, game, "start", events, user_id=user_id)
    await db.flush()
    return GameState(game, engine)


async def get_game(db: AsyncSession, game_id: UUID, user_id: int) -> GameState:
    """Return the game to one of its players. If the time is up, the turn passes first."""
    state, _ = await _lock_game(db, game_id, user_id)
    return state


async def act(
    db: AsyncSession, game_id: UUID, user_id: int, action_id: UUID, name: str, action: Action
) -> GameState:
    """Apply a player's action. Repeating an action ID returns the state without applying it."""
    state, room = await _lock_game(db, game_id, user_id)
    repeated = select(GameHistory.id).where(
        GameHistory.game_id == game_id,
        GameHistory.user_id == user_id,
        GameHistory.action_id == action_id,
    )
    if await db.scalar(repeated) is None:
        await _apply(db, state, room, name, action, user_id=user_id, action_id=action_id)
    return state


async def forfeit(db: AsyncSession, room: GameRoom, user_id: int) -> None:
    """Take a player out of the room's active game, if there is one. The room must be locked."""
    game = await queries.find_active_game(db, room)
    if game:
        state = GameState(game, UnoGame.from_dict(game.snapshot))
        await _apply(db, state, room, "leave", lambda e: e.remove_player(user_id), user_id=user_id)


async def _lock_game(db: AsyncSession, game_id: UUID, user_id: int) -> tuple[GameState, GameRoom]:
    room_id = await db.scalar(select(Game.room_id).where(Game.id == game_id))
    room = await queries.lock_room(db, room_id) if room_id else None
    if room is None:
        raise RoomError(RoomErrorCode.GAME_NOT_FOUND)
    game = await db.get_one(Game, game_id, populate_existing=True)
    state = GameState(game, UnoGame.from_dict(game.snapshot))
    if user_id not in state.engine.players:
        raise RoomError(RoomErrorCode.GAME_NOT_FOUND)
    if game.decision_deadline and game.decision_deadline <= datetime.now(UTC):
        await _apply(db, state, room, "timeout", lambda engine: engine.timeout())
    return state, room


async def _apply(
    db: AsyncSession,
    state: GameState,
    room: GameRoom,
    name: str,
    action: Action,
    *,
    user_id: int | None = None,
    action_id: UUID | None = None,
) -> None:
    """Run an engine action and save its effects. The room must be locked."""
    game, engine = state.game, state.engine
    decision = engine.decision
    events = action(engine)
    game.snapshot = engine.to_dict()
    game.snapshot_version += 1
    # Actions such as calling UNO must not give the current player more time.
    if engine.decision != decision:
        game.decision_deadline = _new_deadline()
    _log(db, game, name, events, user_id=user_id, action_id=action_id)
    if engine.phase is Phase.FINISHED:
        await _finish(db, state, room)
    await db.flush()


async def _finish(db: AsyncSession, state: GameState, room: GameRoom) -> None:
    """Save the results. The room opens again for another game."""
    game = state.game
    game.status = GameStatus.FINISHED
    game.finished_at = datetime.now(UTC)
    game.decision_deadline = None
    room.status = RoomStatus.OPEN
    # In order of ID: two games ending at once then lock shared players in the same order.
    for result in sorted(state.engine.results(), key=lambda result: result.player):
        db.add(
            GameResult(
                game_id=game.id,
                user_id=result.player,
                placement=result.placement,
                score=result.score,
            )
        )
        await db.execute(
            update(UserStatistics)
            .where(UserStatistics.user_id == result.player)
            .values(
                games_played=UserStatistics.games_played + 1,
                wins=UserStatistics.wins + int(result.placement == 1),
                total_score=UserStatistics.total_score + result.score,
            )
        )


def _new_deadline() -> datetime:
    return datetime.now(UTC) + timedelta(seconds=TURN_SECONDS)


def _log(
    db: AsyncSession,
    game: Game,
    name: str,
    events: Sequence[Event],
    *,
    user_id: int | None = None,
    action_id: UUID | None = None,
) -> None:
    db.add(
        GameHistory(
            game_id=game.id,
            sequence=game.snapshot_version,
            user_id=user_id,
            action_id=action_id,
            event_type=name,
            payload={"events": [asdict(event) for event in events]},
        )
    )
