from collections.abc import AsyncIterator
from typing import Any

import jwt
import pytest
from aiogram import Bot
from aiohttp import web
from aiohttp.test_utils import TestServer
from httpx2 import AsyncClient
from sqlalchemy import update

from api.conftest import make_client
from api.helpers import Player, error, fields, open_room, sign, sign_in, start_game
from api.test_votes import miss_a_turn, vote
from app.database import Sessions
from app.models import GameRoom, RoomStatus
from app.services.livekit import VoiceServer, check_settings

SECRET = "voice-secret-" * 4


class FakeLiveKit:
    """Records who is removed from which voice chat."""

    def __init__(self) -> None:
        self.removed: list[tuple[str, str]] = []
        self.status = 200
        self.answer = "{}"

    async def remove(self, request: web.Request) -> web.Response:
        body = await request.json()
        token = request.headers["Authorization"].removeprefix("Bearer ")
        claims = jwt.decode(token, SECRET, algorithms=["HS256"], issuer="key")
        assert claims["video"] == {"room": body["room"], "roomAdmin": True}
        self.removed.append((body["room"], body["identity"]))
        return web.json_response({}, status=self.status)

    async def list_rooms(self, _: web.Request) -> web.Response:
        return web.Response(status=self.status, text=self.answer)


@pytest.fixture
async def livekit() -> AsyncIterator[tuple[FakeLiveKit, str]]:
    fake, app = FakeLiveKit(), web.Application()
    app.router.add_post("/twirp/livekit.RoomService/RemoveParticipant", fake.remove)
    app.router.add_post("/twirp/livekit.RoomService/ListRooms", fake.list_rooms)
    async with TestServer(app) as server:
        yield fake, str(server.make_url("/"))


@pytest.fixture
async def voice(
    sessions: Sessions, bot: Bot, livekit: tuple[FakeLiveKit, str]
) -> AsyncIterator[AsyncClient]:
    """A client of an API that has voice chat."""
    async with make_client(sessions, bot, (livekit[1], "key", SECRET)) as client:
        yield client


def read(access: dict[str, Any]) -> dict[str, Any]:
    claims: dict[str, Any] = jwt.decode(access["token"], SECRET, algorithms=["HS256"], issuer="key")
    return claims


async def test_players_may_speak_and_listen_only_in_their_own_room(voice: AsyncClient) -> None:
    ali, vali, stranger = [await sign_in(voice, number) for number in (1, 2, 3)]
    room = await open_room(ali, vali)
    path = f"/rooms/{room['id']}/voice"

    access = (await vali.post(path)).json()

    claims = read(access)
    assert access["url"].startswith("ws://127.0.0.1")
    assert claims["sub"] == str(vali.id)
    assert claims["exp"] - claims["nbf"] == 120
    assert claims["video"] == {
        "room": room["id"],
        "roomJoin": True,
        "canSubscribe": True,
        "canPublish": True,
        "canPublishSources": ["microphone"],
        "canPublishData": False,
    }
    assert error(await stranger.post(path)) == (404, "room_not_found")


async def test_voice_goes_on_during_the_game_and_ends_with_the_room(
    voice: AsyncClient, sessions: Sessions
) -> None:
    ali, vali = [await sign_in(voice, number) for number in (1, 2)]
    path = f"/rooms/{(await start_game(ali, vali))['room_id']}/voice"
    assert (await vali.post(path)).status_code == 200

    async with sessions.begin() as db:
        await db.execute(update(GameRoom).values(status=RoomStatus.CLOSED))

    assert error(await vali.post(path)) == (409, "room_closed")


async def test_strangers_in_quick_rooms_have_no_voice_chat(voice: AsyncClient) -> None:
    player = await sign_in(voice, 1)
    room = (await player.post("/rooms/quick")).json()

    assert error(await player.post(f"/rooms/{room['id']}/voice")) == (409, "no_voice_chat")


async def test_leaving_or_being_removed_ends_the_voice_chat(
    voice: AsyncClient, livekit: tuple[FakeLiveKit, str], caplog: pytest.LogCaptureFixture
) -> None:
    fake, _ = livekit
    owner, vali, gani = [await sign_in(voice, number) for number in (1, 2, 3)]
    room = await open_room(owner, vali, gani)

    await owner.post(f"/rooms/{room['id']}/remove", user_id=vali.id)
    assert fake.removed == [(room["id"], str(vali.id))]
    refused = await vali.post(f"/rooms/{room['id']}/voice")
    assert error(refused) == (403, "removed_from_room")

    fake.status = 500  # trouble with LiveKit does not keep anyone in the room
    assert (await gani.post(f"/rooms/{room['id']}/leave")).status_code == 204
    assert fake.removed[1:] == [(room["id"], str(gani.id))]
    assert "LiveKit did not remove a player: HTTP 500" in caplog.text


async def test_a_player_voted_out_leaves_the_voice_chat_too(
    voice: AsyncClient, livekit: tuple[FakeLiveKit, str], sessions: Sessions
) -> None:
    fake, _ = livekit
    absent, first, second = [await sign_in(voice, number) for number in (1, 2, 3)]
    path = await miss_a_turn(absent, [first, second], sessions)
    room_id = (await first.get(path)).json()["room_id"]

    await vote(first, path, absent)
    assert fake.removed == []
    await vote(second, path, absent)

    assert fake.removed == [(room_id, str(absent.id))]


@pytest.mark.parametrize(
    ("status", "answer", "logged"),
    [
        (200, "{}", "LiveKit accepts the settings"),
        (401, "invalid API key", "does not know this LIVEKIT_API_KEY"),
        (401, "invalid authorization token: signature", "LIVEKIT_API_SECRET does not belong"),
        (404, "nothing here", "no LiveKit at LIVEKIT_URL (HTTP 404)"),
    ],
)
async def test_the_log_tells_what_is_wrong_with_the_settings(
    livekit: tuple[FakeLiveKit, str],
    caplog: pytest.LogCaptureFixture,
    status: int,
    answer: str,
    logged: str,
) -> None:
    caplog.set_level("INFO")
    fake, url = livekit
    fake.status, fake.answer = status, answer

    await check_settings(VoiceServer(url.replace("http", "ws").rstrip("/"), "key", SECRET))

    assert logged in caplog.text
    assert SECRET not in caplog.text


@pytest.mark.parametrize("url", ["ws://127.0.0.1:1", "wss://"])
async def test_a_wrong_address_does_not_stop_the_server(
    caplog: pytest.LogCaptureFixture, url: str
) -> None:
    await check_settings(VoiceServer(url, "key", SECRET))

    assert "no LiveKit at LIVEKIT_URL" in caplog.text


async def test_without_livekit_the_app_hides_voice_chat(
    http: AsyncClient, voice: AsyncClient, players: list[Player]
) -> None:
    body = {"init_data": sign(fields(1))}
    answers = [await client.post("/api/v1/auth/telegram", json=body) for client in (http, voice)]
    assert [answer.json()["voice_chat"] for answer in answers] == [False, True]

    room = await open_room(*players)
    assert error(await players[0].post(f"/rooms/{room['id']}/voice")) == (409, "no_voice_chat")
    assert (await players[1].post(f"/rooms/{room['id']}/leave")).status_code == 204
