"""The running server pushes changes over real WebSockets."""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from sqlalchemy import text, update
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed

from api.helpers import Player, open_room, sign_in, start_game
from app.database import Sessions
from app.models import Game, GameRoom
from app.realtime import websocket
from app.services.rooms import join_room

type State = dict[str, Any]


class Socket:
    def __init__(self, connection: ClientConnection) -> None:
        self.connection = connection

    async def until(self, condition: Callable[[State], bool]) -> State:
        """Read states until one fits."""
        async with asyncio.timeout(5):
            while True:
                state: State = json.loads(await self.connection.recv())
                if condition(state):
                    return state

    async def closed(self) -> tuple[int, str]:
        async with asyncio.timeout(5):
            while True:
                try:
                    await self.connection.recv()
                except ConnectionClosed as error:
                    assert error.rcvd
                    return error.rcvd.code, error.rcvd.reason


@asynccontextmanager
async def listen(http: AsyncClient, path: str, hello: str | bytes) -> AsyncIterator[Socket]:
    url = str(http.base_url).replace("http", "ws").rstrip("/")
    async with connect(f"{url}/ws/v1{path}") as connection:
        await connection.send(hello)
        yield Socket(connection)


def watch(player: Player, path: str) -> Any:
    token = player.headers["Authorization"].removeprefix("Bearer ")
    return listen(player.http, path, json.dumps({"token": token}))


async def set_deadline(sessions: Sessions, seconds: float) -> None:
    async with sessions.begin() as db:
        deadline = datetime.now(UTC) + timedelta(seconds=seconds)
        await db.execute(update(Game).values(decision_deadline=deadline))


@pytest.fixture
async def people(server: AsyncClient) -> list[Player]:
    return [await sign_in(server, number) for number in (1, 2, 3)]


async def test_messages_arrive_at_once(people: list[Player]) -> None:
    game = await start_game(*people)
    async with watch(people[1], f"/games/{game['id']}") as socket:
        await socket.until(lambda g: g["messages"] == [])

        await people[0].post(f"/games/{game['id']}/messages", text="Salom")

        state = await socket.until(lambda g: bool(g["messages"]))
        assert state["messages"][0]["text"] == "Salom"


async def test_lobby_shows_changes_made_by_any_process(
    people: list[Player], committed_sessions: Sessions
) -> None:
    owner, guest, late = people
    room = await open_room(owner, guest)
    async with watch(guest, f"/rooms/{room['id']}") as socket:
        assert await socket.until(lambda _: True) == room

        # The bot process joins people like this, without the API.
        async with committed_sessions.begin() as db:
            await join_room(db, late.id, room["code"])
        state = await socket.until(lambda r: len(r["players"]) == 3)
        assert state["players"][2]["id"] == late.id

        game = (await owner.post(f"/rooms/{room['id']}/start")).json()
        await socket.until(lambda r: r["active_game_id"] == game["id"])

        await guest.post(f"/rooms/{room['id']}/leave")
        assert await socket.closed() == (4404, "room_not_found")


async def test_every_player_gets_each_move_with_only_their_own_cards(people: list[Player]) -> None:
    game = await start_game(*people)
    path = f"/games/{game['id']}"
    async with (
        watch(people[0], path) as a,
        watch(people[1], path) as b,
        watch(people[2], path) as c,
    ):
        before = [await socket.until(lambda _: True) for socket in (a, b, c)]
        assert {state["version"] for state in before} == {game["version"]}
        current = next(p for p in people if p.id == game["current_player_id"])
        if game["phase"] == "choose_color":
            move = await current.act(game["id"], "choose-color", color="red")
        else:
            move = await current.act(game["id"], "draw")
        version = move.json()["version"]
        assert version == game["version"] + 1

        after = [await s.until(lambda g: g["version"] == version) for s in (a, b, c)]

    hands = [{card["id"] for card in state["hand"]} for state in after]
    assert not (hands[0] & hands[1] or hands[1] & hands[2] or hands[0] & hands[2])
    assert all(
        set(player) == {"id", "name", "photo_url", "card_count", "place"}
        for state in after
        for player in state["players"]
    )


@pytest.mark.parametrize("hello", ['{"token": "forged"}', "not json", "{}", b"\x00"])
async def test_needs_a_valid_session(people: list[Player], hello: str | bytes) -> None:
    game = await start_game(*people)

    async with listen(people[0].http, f"/games/{game['id']}", hello) as socket:
        assert await socket.closed() == (4401, "unauthorized")


async def test_silent_connection_is_closed(
    people: list[Player], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(websocket, "SIGN_IN_SECONDS", 0.05)
    url = str(people[0].http.base_url).replace("http", "ws").rstrip("/")

    async with connect(f"{url}/ws/v1/games/{uuid4()}") as connection:
        assert await Socket(connection).closed() == (4401, "unauthorized")


async def test_outsiders_are_refused(people: list[Player]) -> None:
    game = await start_game(*people[:2])
    stranger = people[2]

    for path, code in [
        (f"/games/{game['id']}", "game_not_found"),
        (f"/games/{uuid4()}", "game_not_found"),
        (f"/rooms/{game['room_id']}", "room_not_found"),
        (f"/rooms/{uuid4()}", "room_not_found"),
    ]:
        async with watch(stranger, path) as socket:
            assert await socket.closed() == (4404, code)


async def test_closed_rooms_cannot_be_watched(
    people: list[Player], committed_sessions: Sessions
) -> None:
    room = await open_room(people[0])
    async with watch(people[0], f"/rooms/{room['id']}") as socket:
        await socket.until(lambda _: True)
        async with committed_sessions.begin() as db:
            long_ago = datetime(2026, 1, 1, tzinfo=UTC)
            await db.execute(update(GameRoom).values(updated_at=long_ago))

        assert await socket.closed() == (4409, "room_closed")


async def test_talking_to_the_server_ends_the_connection(people: list[Player]) -> None:
    room = await open_room(people[0])
    async with watch(people[0], f"/rooms/{room['id']}") as socket:
        await socket.until(lambda _: True)
        await socket.connection.send("hello?")
        assert (await socket.closed())[0] == 1000


async def test_turn_passes_when_the_time_is_up(
    people: list[Player], committed_sessions: Sessions
) -> None:
    game = await start_game(*people)
    async with watch(people[0], f"/games/{game['id']}") as socket:
        await socket.until(lambda _: True)
        await set_deadline(committed_sessions, 0)

        state = await socket.until(lambda g: g["version"] > game["version"])

    assert state["decision"] > game["decision"]
    assert state["seconds_left"] > 15


async def test_state_is_repeated_without_changes(
    people: list[Player], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(websocket, "REPEAT_SECONDS", 0.05)
    room = await open_room(people[0])
    async with watch(people[0], f"/rooms/{room['id']}") as socket:
        for _ in range(3):
            assert await socket.until(lambda _: True) == room


async def test_changes_arrive_again_after_losing_the_database_connection(
    people: list[Player], committed_sessions: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner, guest, _ = people
    room = await open_room(owner)
    async with watch(owner, f"/rooms/{room['id']}") as socket:
        await socket.until(lambda _: True)
        # The listening connection only listens and checks itself, so its last statement shows
        # which one it is.
        async with committed_sessions.begin() as db:
            killed = await db.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = current_database() "
                    "AND (query LIKE 'LISTEN%' OR query = 'SELECT 1')"
                )
            )
            assert len(killed.all()) == 1
        await guest.post(f"/rooms/{room['id']}/join", code=room["code"])

        async with asyncio.timeout(9):
            while len(json.loads(await socket.connection.recv())["players"]) < 2:
                pass
