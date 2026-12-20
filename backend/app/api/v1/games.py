from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, Db
from app.models import User
from app.schemas.chat import MessageOut, NewMessage
from app.schemas.games import (
    AnswerDrawFour,
    CardOut,
    ChooseColor,
    GameAction,
    GameOut,
    GamePlayerOut,
    PlayCard,
    ResultOut,
    seconds_until,
)
from app.schemas.users import PublicUser
from app.services.chat import get_messages, send_message
from app.services.games import Action, GameState, act, get_game

router = APIRouter(prefix="/games/{game_id}", tags=["games"])


async def describe_game(db: AsyncSession, state: GameState, user_id: int) -> GameOut:
    """Build the response only from the player's own view, never from the full state."""
    view = state.engine.view_for(user_id)
    users = {u.id: u for u in await db.scalars(select(User).where(User.id.in_(view.players)))}
    finished = state.engine.winner is not None
    return GameOut(
        id=state.game.id,
        version=state.game.snapshot_version,
        room_id=state.game.room_id,
        phase=view.phase,
        players=[
            GamePlayerOut(
                **PublicUser.of(users[player]).model_dump(), card_count=view.card_counts[player]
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
        results=[
            ResultOut(user_id=r.player, placement=r.placement, score=r.score)
            for r in state.engine.results()
        ]
        if finished
        else None,
        messages=[
            MessageOut(id=m.id, user_id=user.id, name=PublicUser.of(user).name, text=m.text)
            for m, user in await get_messages(db, state.game.id)
        ],
    )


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


@router.post("/challenge")
async def challenge(game_id: UUID, body: AnswerDrawFour, user: CurrentUser, db: Db) -> GameOut:
    """Challenge a Wild Draw Four, or accept it."""
    if body.accept:
        return await _act(db, game_id, user, body, "accept", lambda g: g.accept_draw_four(user.id))
    return await _act(
        db, game_id, user, body, "challenge", lambda g: g.challenge_draw_four(user.id)
    )


@router.post("/uno")
async def call_uno(game_id: UUID, body: GameAction, user: CurrentUser, db: Db) -> GameOut:
    return await _act(db, game_id, user, body, "uno", lambda g: g.call_uno(user.id))


@router.post("/catch")
async def catch_uno(game_id: UUID, body: GameAction, user: CurrentUser, db: Db) -> GameOut:
    """Report the player who forgot to call UNO."""
    return await _act(db, game_id, user, body, "catch", lambda g: g.catch_uno(user.id))
