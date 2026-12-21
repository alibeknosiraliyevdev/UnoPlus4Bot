from datetime import UTC, datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, Field

from app.game_engine import Card, Color, Phase, Value
from app.schemas.chat import MessageOut
from app.schemas.users import PublicUser


class GameAction(BaseModel):
    action_id: UUID = Field(
        description="New for each action. Send the same one again when repeating a failed request."
    )


class PlayCard(GameAction):
    card_id: int
    color: Color | None = Field(None, description="Only for wild cards; can also be chosen later")


class ChooseColor(GameAction):
    color: Color


class CardOut(BaseModel):
    id: int
    value: Value
    color: Color | None

    @classmethod
    def of(cls, card: Card) -> Self:
        return cls(id=card.id, value=card.value, color=card.color)


class GamePlayerOut(PublicUser):
    card_count: int
    place: int | None = Field(description="Set once the player has no cards left")


class ResultOut(BaseModel):
    user_id: int
    name: str = Field(description="Given here because the player may have left the game")
    placement: int
    score: int


class UnoCallOut(BaseModel):
    sequence: int = Field(description="Grows with each change of the game; tells calls apart")
    user_id: int


class RemovalVoteOut(BaseModel):
    user_id: int = Field(description="The current player, who has missed a turn")
    votes: int
    needed: int = Field(description="More than half of the others at the table")
    voted: bool = Field(description="Whether you have voted")


class GameOut(BaseModel):
    """The game as one player sees it. Other players' cards are only counted."""

    id: UUID
    version: int = Field(description="Grows with each change; ignore older states")
    room_id: UUID
    phase: Phase
    players: list[GamePlayerOut] = Field(description="In seating order")
    hand: list[CardOut]
    playable_card_ids: list[int]
    top_card: CardOut
    color: Color | None
    draw_pile_count: int
    current_player_id: int
    direction: int = Field(description="1 in seating order, -1 against it")
    decision: int = Field(description="Grows with each new decision")
    seconds_left: float | None
    uno_pending_player_id: int | None = Field(description="Has not called UNO and can be caught")
    pending_draw: int = Field(
        description="Cards from draw cards for the current player: play another one or draw them"
    )
    last_uno_call: UnoCallOut | None = Field(
        description="The latest UNO call, so that every player can hear it"
    )
    removal_vote: RemovalVoteOut | None = Field(
        description="Set while the others can vote to send away the current player"
    )
    results: list[ResultOut] | None = Field(description="Set once the game is over")
    messages: list[MessageOut] = Field(
        description="The newest ones, in order. A new message does not change `version`"
    )


def seconds_until(deadline: datetime | None) -> float | None:
    """Time left instead of a point in time, because the player's clock may be wrong."""
    if deadline is None:
        return None
    return max(0.0, round((deadline - datetime.now(UTC)).total_seconds(), 1))
