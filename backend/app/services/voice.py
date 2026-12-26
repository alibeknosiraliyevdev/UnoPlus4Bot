"""Who may join the voice chat of a room."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RoomMode, RoomStatus
from app.services.errors import RoomError, RoomErrorCode
from app.services.livekit import VoiceServer
from app.services.rooms import get_room


async def give_access(
    db: AsyncSession, server: VoiceServer | None, room_id: UUID, user_id: int
) -> str:
    """Let someone who sits in the room join its voice chat. Strangers in quick rooms have none."""
    room = await get_room(db, room_id, user_id)
    if server is None or room.mode is RoomMode.QUICK:
        raise RoomError(RoomErrorCode.NO_VOICE_CHAT)
    if room.status is RoomStatus.CLOSED:
        raise RoomError(RoomErrorCode.CLOSED)
    grant = {
        "room": str(room_id),
        "roomJoin": True,
        "canSubscribe": True,
        "canPublish": True,
        "canPublishSources": ["microphone"],
        "canPublishData": False,  # what LiveKit does not forbid is allowed
    }
    return server.sign(grant, sub=str(user_id))
