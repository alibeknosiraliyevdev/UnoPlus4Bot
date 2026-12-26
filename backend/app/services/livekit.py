"""LiveKit, the server the voices go through."""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from aiohttp import ClientError, ClientSession, ClientTimeout

logger = logging.getLogger(__name__)

# Only for connecting: LiveKit renews the access of those who are connected.
ACCESS_LIFETIME = timedelta(minutes=2)
TIMEOUT = ClientTimeout(total=10)


@dataclass(frozen=True)
class VoiceServer:
    """A LiveKit project."""

    url: str
    """Begins with ws:// or wss://."""
    key: str
    secret: str = field(repr=False)

    def sign(self, grant: dict[str, Any], **claims: Any) -> str:
        now = datetime.now(UTC)
        payload = {"iss": self.key, "nbf": now, "exp": now + ACCESS_LIFETIME, "video": grant}
        return jwt.encode(payload | claims, self.secret, algorithm="HS256")


async def end_access(server: VoiceServer | None, room_id: UUID, user_id: int) -> None:
    """Disconnect someone who has left the room. The app does so itself, unless it is modified."""
    if server is None:
        return
    # http:// or https:// at the same address
    url = f"http{server.url.removeprefix('ws')}/twirp/livekit.RoomService/RemoveParticipant"
    token = server.sign({"room": str(room_id), "roomAdmin": True})
    body = {
        "room": str(room_id),
        "identity": str(user_id),
        # Also makes the access they got before worthless.
        "revoke_token_ts": int(datetime.now(UTC).timestamp()),
    }
    try:
        async with (
            ClientSession(timeout=TIMEOUT) as http,
            http.post(url, json=body, headers={"Authorization": f"Bearer {token}"}) as response,
        ):
            # 404: they were not in the voice chat.
            if response.status not in (200, 404):
                logger.warning("LiveKit did not remove a player: HTTP %d", response.status)
    except (ClientError, TimeoutError) as error:
        logger.warning("LiveKit did not remove a player: %s", type(error).__name__)
