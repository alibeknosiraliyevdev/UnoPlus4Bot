from uuid import UUID

from pydantic import BaseModel, Field

from app.models import RoomMode, RoomStatus
from app.schemas.chat import MessageOut
from app.schemas.users import PublicUser


class RemovePlayer(BaseModel):
    user_id: int


class JoinRoom(BaseModel):
    code: str = Field(max_length=32, description="Invitation code of the room")


class RoomPlayer(PublicUser):
    seat: int


class RoomPreview(BaseModel):
    """What someone with the code sees before joining."""

    id: UUID
    mode: RoomMode
    status: RoomStatus
    owner: PublicUser
    player_count: int
    max_players: int


class Room(BaseModel):
    id: UUID
    mode: RoomMode
    status: RoomStatus
    owner_id: int
    max_players: int
    code: str
    invitation_link: str
    players: list[RoomPlayer]
    active_game_id: UUID | None
    starts_in: float | None = Field(description="Seconds until a quick game starts by itself")
    messages: list[MessageOut] = Field(
        description="The newest ones written while waiting, in order. Deleted when the room closes"
    )
