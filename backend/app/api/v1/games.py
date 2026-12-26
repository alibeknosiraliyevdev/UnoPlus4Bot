from uuid import UUID

from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AppSettings, CurrentUser, Db
from app.game_engine import Phase
from app.models import GameHistory, User
from app.schemas.chat import MessageOut, NewMessage
from app.schemas.games import (
    CardOut,
    ChooseColor,
    GameAction,
    GameOut,
    GamePlayerOut,
    PlayCard,
    RemovalVoteOut,
    ResultOut,
    UnoCallOut,
    seconds_until,
)
from app.schemas.rooms import RemovePlayer
from app.schemas.users import PublicUser
from app.services import rooms
from app.services.chat import get_messages, send_message
from app.services.games import Action, GameState, act, count_removal_votes, get_game
from app.services.livekit import end_access

router = APIRouter(prefix="/games/{game_id}", tags=["games"])

# The name the UNO action is logged under.
UNO_CALL = "uno"


async def describe_game(db: AsyncSession, state: GameState, user_id: int) -> GameOut:
    """Build the response only from the player's own view, never from the full state."""
    view = state.engine.view_for(user_id)
    results = state.engine.results() if view.phase is Phase.FINISHED else None
    ids = {*view.players, *(result.player for result in results or [])}
    users = {u.id: u for u in await db.scalars(select(User).where(User.id.in_(ids)))}
    places = {player: place for place, player in enumerate(view.finished, start=1)}
    return GameOut(
        id=state.game.id,
        version=state.game.snapshot_version,
        room_id=state.game.room_id,
        phase=view.phase,
        players=[
            GamePlayerOut(
                **PublicUser.of(users[player]).model_dump(),
                card_count=view.card_counts[player],
                place=places.get(player),
            )
            for player in view.players
        ],
        hand=[CardOut.of(card) for card in view.hand],
        playable_card_ids=view.playable_card_ids,
        top_card=CardOut.of(view.top_card),
        color=view.color,
        draw_pile_count=view.draw_pile_count,
        current_player_id=view.current_player,
        direction=view.direction,
        decision=view.decision,
        seconds_left=seconds_until(state.game.decision_deadline),
        uno_pending_player_id=view.uno_pending,
        pending_draw=view.pending_draw,
        last_uno_call=await _last_uno_call(db, state),
        removal_vote=await _removal_vote(db, state, user_id),
        results=[
            ResultOut(
                user_id=r.player,
                name=PublicUser.of(users[r.player]).name,
                placement=r.placement,
                score=r.score,
            )
            for r in results
        ]
        if results
        else None,
        messages=[
            MessageOut(id=m.id, user_id=user.id, name=PublicUser.of(user).name, text=m.text)
            for m, user in await get_messages(db, state.game.id)
        ],
    )


async def _removal_vote(db: AsyncSession, state: GameState, user_id: int) -> RemovalVoteOut | None:
    count = await count_removal_votes(db, state)
    if count is None:
        return None
    return RemovalVoteOut(
        user_id=count.target,
        votes=len(count.voters),
        needed=count.needed,
        voted=user_id in count.voters,
    )


async def _last_uno_call(db: AsyncSession, state: GameState) -> UnoCallOut | None:
    call = (
        await db.execute(
            select(GameHistory.sequence, GameHistory.user_id)
            .where(GameHistory.game_id == state.game.id, GameHistory.event_type == UNO_CALL)
            .order_by(GameHistory.sequence.desc())
            .limit(1)
        )
    ).first()
    if call is None or call.user_id is None:
        return None
    return UnoCallOut(sequence=call.sequence, user_id=call.user_id)


async def _act(
    db: AsyncSession, game_id: UUID, user: User, body: GameAction, name: str, action: Action
) -> GameOut:
    state = await act(db, game_id, user.id, body.action_id, name, action)
    return await describe_game(db, state, user.id)


@router.get("")
async def read_game(game_id: UUID, user: CurrentUser, db: Db) -> GameOut:
    return await describe_game(db, await get_game(db, game_id, user.id), user.id)


@router.post("/messages", status_code=204)
async def write_message(game_id: UUID, body: NewMessage, user: CurrentUser, db: Db) -> None:
    """Say something to the other players. At most five messages in ten seconds."""
    await send_message(db, game_id, user.id, body.text)


@router.post("/play")
async def play(game_id: UUID, body: PlayCard, user: CurrentUser, db: Db) -> GameOut:
    return await _act(
        db, game_id, user, body, "play", lambda g: g.play(user.id, body.card_id, body.color)
    )


@router.post("/draw")
async def draw(game_id: UUID, body: GameAction, user: CurrentUser, db: Db) -> GameOut:
    return await _act(db, game_id, user, body, "draw", lambda g: g.draw(user.id))


@router.post("/pass")
async def pass_turn(game_id: UUID, body: GameAction, user: CurrentUser, db: Db) -> GameOut:
    """Keep the card just drawn."""
    return await _act(db, game_id, user, body, "pass", lambda g: g.pass_turn(user.id))


@router.post("/choose-color")
async def choose_color(game_id: UUID, body: ChooseColor, user: CurrentUser, db: Db) -> GameOut:
    return await _act(
        db, game_id, user, body, "choose_color", lambda g: g.choose_color(user.id, body.color)
    )


@router.post("/uno")
async def call_uno(game_id: UUID, body: GameAction, user: CurrentUser, db: Db) -> GameOut:
    return await _act(db, game_id, user, body, UNO_CALL, lambda g: g.call_uno(user.id))


@router.post("/remove", status_code=204)
async def vote_to_remove(
    game_id: UUID,
    body: RemovePlayer,
    user: CurrentUser,
    db: Db,
    settings: AppSettings,
    background: BackgroundTasks,
) -> None:
    """Vote to send away the current player after they have missed a turn.

    When more than half of the others agree, the player is out of the game and the room. Their
    acting first cancels the votes. The new state comes over the WebSocket.
    """
    left = await rooms.vote_to_remove(db, game_id, user.id, body.user_id)
    if left:
        background.add_task(end_access, settings.voice_server, left, body.user_id)


@router.post("/catch")
async def catch_uno(game_id: UUID, body: GameAction, user: CurrentUser, db: Db) -> GameOut:
    """Report the player who forgot to call UNO."""
    return await _act(db, game_id, user, body, "catch", lambda g: g.catch_uno(user.id))
