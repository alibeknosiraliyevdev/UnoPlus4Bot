"""Playing games.

Friends and groups can play again in their room. A quick room closes when its game ends.

PostgreSQL holds the state of every game. Each function locks the game's room first, so actions on
one game are applied one at a time.
"""

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.game_engine import MIN_PLAYERS, TURN_SECONDS, Event, Phase, UnoGame
from app.models import (
    Game,
    GameHistory,
    GameMessage,
    GameNotice,
    GameResult,
    GameRoom,
    GameStatus,
    RemovalVote,
    RoomMode,
    RoomStatus,
    UserStatistics,
)
from app.repositories import rooms as queries
from app.services.errors import RoomError, RoomErrorCode

type Action = Callable[[UnoGame], list[Event]]

# A game is stopped after nobody has acted for this many rounds.
MAX_IDLE_ROUNDS = 2
# A player who misses this many turns in a row is out. More than the idle rounds, so that a game
# everyone has abandoned gets no winner.
MAX_MISSED_TURNS = 3


@dataclass(frozen=True, slots=True)
class GameState:
    game: Game
    engine: UnoGame


async def start_game(db: AsyncSession, room_id: UUID, user_id: int) -> GameState:
    room = await queries.lock_room(db, room_id)
    players = [user.id for _, user in await queries.get_members(db, room)] if room else []
    if room is None or user_id not in players:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    # Quick games start by themselves. In a group anyone may start, because the person who opened
    # the room may be away.
    if room.mode is RoomMode.QUICK or (room.mode is RoomMode.PRIVATE and room.owner_id != user_id):
        raise RoomError(RoomErrorCode.NOT_OWNER)
    if room.status is RoomStatus.CLOSED:
        raise RoomError(RoomErrorCode.CLOSED)
    if room.status is RoomStatus.PLAYING:
        raise RoomError(RoomErrorCode.PLAYING)
    if len(players) < MIN_PLAYERS:
        raise RoomError(RoomErrorCode.NOT_ENOUGH_PLAYERS)
    return await _deal(db, room, players, user_id)


async def start_quick_game(db: AsyncSession, room_id: UUID) -> None:
    """Start the game in a quick room whose waiting time is over."""
    room = await queries.lock_room(db, room_id)
    if (
        room
        and room.status is RoomStatus.OPEN
        and room.starts_at
        and room.starts_at <= datetime.now(UTC)
    ):
        players = [user.id for _, user in await queries.get_members(db, room)]
        await _deal(db, room, players)


async def _deal(
    db: AsyncSession, room: GameRoom, players: Sequence[int], user_id: int | None = None
) -> GameState:
    engine, events = UnoGame.start(players)
    game = Game(room_id=room.id, snapshot=engine.to_dict(), decision_deadline=_new_deadline())
    room.status = RoomStatus.PLAYING
    room.starts_at = None
    db.add(game)
    await db.flush()
    _log(db, game, "start", events, user_id=user_id)
    _leave_notice(db, game, room)
    await db.flush()
    await queries.announce(db, room)
    return GameState(game, engine)


async def get_game(db: AsyncSession, game_id: UUID, user_id: int) -> GameState:
    """Return the game to one of its players. If the time is up, the turn passes first."""
    game = await db.get(Game, game_id)
    if game is None:
        raise RoomError(RoomErrorCode.GAME_NOT_FOUND)
    if _is_expired(game):
        state, _ = await lock_game(db, game_id)
    else:
        state = GameState(game, UnoGame.from_dict(game.snapshot))
    check_access(state, user_id)
    return state


async def act(
    db: AsyncSession, game_id: UUID, user_id: int, action_id: UUID, name: str, action: Action
) -> GameState:
    """Apply a player's action. Repeating an action ID returns the state without applying it."""
    state, room = await lock_game(db, game_id)
    check_access(state, user_id)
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


async def expire_turn(db: AsyncSession, game_id: UUID) -> int | None:
    """Pass the turn if its time is up, or stop the game if everyone seems to be gone.

    A game somebody has already won is not stopped: the players who are gone are taken out one by
    one until it ends, so the winner keeps the win.

    If the current player has missed too many turns, change nothing and return their ID: they have
    to leave the room.
    """
    room, game = await _lock_rows(db, game_id)
    if not _is_expired(game):
        return None
    state = GameState(game, UnoGame.from_dict(game.snapshot))
    idle_turns = MAX_IDLE_ROUNDS * len(state.engine.active_players)
    latest = (
        select(GameHistory.event_type)
        .where(GameHistory.game_id == game_id)
        .order_by(GameHistory.sequence.desc())
        .limit(idle_turns)
    )
    if state.engine.winner is None and list(await db.scalars(latest)) == ["timeout"] * idle_turns:
        await _abort(db, game, room)
        return None
    player = state.engine.current_player
    if (
        state.engine.phase is not Phase.CHOOSE_COLOR
        and await count_missed_turns(db, game_id, player) + 1 >= MAX_MISSED_TURNS
    ):
        return player
    await _time_out(db, state, room)
    return None


async def count_missed_turns(db: AsyncSession, game_id: UUID, player: int) -> int:
    """Turns the player has missed since they last did anything.

    Not choosing a color is not counted: when a game begins with it, the same player's turn follows.
    """
    last_action = (
        select(func.coalesce(func.max(GameHistory.sequence), 0))
        .where(GameHistory.game_id == game_id, GameHistory.user_id == player)
        .scalar_subquery()
    )
    missed = select(func.count()).where(
        GameHistory.game_id == game_id,
        GameHistory.sequence > last_action,
        GameHistory.payload.contains({"events": [{"type": "timed_out", "player": player}]}),
        ~GameHistory.payload.contains({"events": [{"type": "color_chosen"}]}),
    )
    return await db.scalar(missed) or 0


async def _abort(db: AsyncSession, game: Game, room: GameRoom) -> None:
    """End a game without results."""
    game.status = GameStatus.ABORTED
    game.finished_at = datetime.now(UTC)
    game.decision_deadline = None
    game.snapshot_version += 1
    await queries.close_room(db, room)
    await _delete_messages(db, game)
    _leave_notice(db, game, room)
    _log(db, game, "abort", [])
    await db.flush()
    await queries.announce(db, room)


def check_access(state: GameState, user_id: int) -> None:
    """To people who do not play in it, a game does not exist."""
    if user_id not in state.engine.players:
        raise RoomError(RoomErrorCode.GAME_NOT_FOUND)
    if state.game.status is GameStatus.ABORTED:
        raise RoomError(RoomErrorCode.GAME_ABORTED)


def _is_expired(game: Game) -> bool:
    return game.decision_deadline is not None and game.decision_deadline <= datetime.now(UTC)


async def _time_out(db: AsyncSession, state: GameState, room: GameRoom) -> None:
    await _apply(db, state, room, "timeout", lambda engine: engine.timeout())


async def lock_game(db: AsyncSession, game_id: UUID) -> tuple[GameState, GameRoom]:
    """Lock the game and bring it up to date."""
    room, game = await _lock_rows(db, game_id)
    state = GameState(game, UnoGame.from_dict(game.snapshot))
    if _is_expired(game):
        await _time_out(db, state, room)
    return state, room


async def _lock_rows(db: AsyncSession, game_id: UUID) -> tuple[GameRoom, Game]:
    room_id = await db.scalar(select(Game.room_id).where(Game.id == game_id))
    room = await queries.lock_room(db, room_id) if room_id else None
    if room is None:
        raise RoomError(RoomErrorCode.GAME_NOT_FOUND)
    return room, await db.get_one(Game, game_id, populate_existing=True)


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
    await queries.announce(db, room)


async def _finish(db: AsyncSession, state: GameState, room: GameRoom) -> None:
    """Save the results."""
    game = state.game
    game.status = GameStatus.FINISHED
    game.finished_at = datetime.now(UTC)
    game.decision_deadline = None
    if room.mode is RoomMode.QUICK:
        await queries.close_room(db, room)
    else:
        room.status = RoomStatus.OPEN
    await _delete_messages(db, game)
    _leave_notice(db, game, room)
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


async def _delete_messages(db: AsyncSession, game: Game) -> None:
    """What the players wrote to each other, and how they voted, is not kept after the game."""
    await db.execute(delete(GameMessage).where(GameMessage.game_id == game.id))
    await db.execute(delete(RemovalVote).where(RemovalVote.game_id == game.id))


@dataclass(frozen=True, slots=True)
class VoteCount:
    target: int
    voters: frozenset[int]
    needed: int
    last_action: int  # see `RemovalVote.last_action`


async def count_removal_votes(db: AsyncSession, state: GameState) -> VoteCount | None:
    """The vote on sending away the current player, if they have missed a turn.

    More than half of the others at the table have to agree. Votes from before the player's last
    action do not count.
    """
    game, engine = state.game, state.engine
    if game.status is not GameStatus.ACTIVE:
        return None
    target = engine.current_player
    if await count_missed_turns(db, game.id, target) == 0:
        return None
    last_action = await db.scalar(
        select(func.coalesce(func.max(GameHistory.sequence), 0)).where(
            GameHistory.game_id == game.id, GameHistory.user_id == target
        )
    )
    voters = await db.scalars(
        select(RemovalVote.voter_id).where(
            RemovalVote.game_id == game.id,
            RemovalVote.target_id == target,
            RemovalVote.last_action == last_action,
        )
    )
    needed = (len(engine.players) - 1) // 2 + 1
    return VoteCount(target, frozenset(voters), needed, last_action or 0)


def _leave_notice(db: AsyncSession, game: Game, room: GameRoom) -> None:
    """Have the bot write to the players. In quick games they are strangers and already present."""
    if room.mode is not RoomMode.QUICK:
        db.add(GameNotice(game_id=game.id))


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
