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


async def _ask(
    server: VoiceServer, method: str, grant: dict[str, Any], body: dict[str, Any]
) -> tuple[int, str]:
    """Call LiveKit's API. Return the HTTP status, 0 if there was no answer, and what it said."""
    # http:// or https:// at the same address
    url = f"http{server.url.removeprefix('ws')}/twirp/livekit.RoomService/{method}"
    headers = {"Authorization": f"Bearer {server.sign(grant)}"}
    try:
        async with (
            ClientSession(timeout=TIMEOUT) as http,
            http.post(url, json=body, headers=headers) as response,
        ):
            return response.status, (await response.text())[:200].strip()
    except (ClientError, TimeoutError, ValueError) as error:  # ValueError: not an address
        return 0, type(error).__name__


async def check_settings(server: VoiceServer) -> None:
    """Tell in the log whether LiveKit accepts the settings: players only see that joining fails."""
    status, answer = await _ask(server, "ListRooms", {"roomList": True}, {})
    if status == 200:
        logger.info("LiveKit accepts the settings of the voice chat")
    elif status == 401 and "API key" in answer:
        logger.error("Voice chat does not work: LiveKit does not know this LIVEKIT_API_KEY")
    elif status == 401:
        logger.error("Voice chat does not work: LIVEKIT_API_SECRET does not belong to the key")
    else:
        reason = f"HTTP {status}" if status else answer
        logger.error("Voice chat does not work: no LiveKit at LIVEKIT_URL (%s)", reason)


async def end_access(server: VoiceServer | None, room_id: UUID, user_id: int) -> None:
    """Disconnect someone who has left the room. The app does so itself, unless it is modified."""
    if server is None:
        return
    room = str(room_id)
    # The time also makes the access they got before worthless.
    now = int(datetime.now(UTC).timestamp())
    body = {"room": room, "identity": str(user_id), "revoke_token_ts": now}
    grant = {"room": room, "roomAdmin": True}
    status, answer = await _ask(server, "RemoveParticipant", grant, body)
    # 404: they were not in the voice chat.
    if status not in (200, 404):
        logger.warning("LiveKit did not remove a player: HTTP %d %s", status, answer)
