import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import urlencode
from uuid import uuid4

from conftest import FAKE_TOKEN
from httpx2 import AsyncClient, Response


def sign(fields: dict[str, str], token: str = FAKE_TOKEN) -> str:
    """Sign Mini App data the way Telegram documents it, independently of the code under test."""
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": signature})


def fields(telegram_id: int = 1, age: int = 0, **user: Any) -> dict[str, str]:
    return {
        "auth_date": str(int(time.time()) - age),
        "query_id": "AAA",
        "user": json.dumps({"id": telegram_id, "first_name": f"User{telegram_id}", **user}),
    }


class Player:
    """A signed-in user of the API."""

    def __init__(self, http: AsyncClient, login: dict[str, Any]) -> None:
        self.http = http
        self.id: int = login["user"]["id"]
        self.headers = {"Authorization": f"Bearer {login['access_token']}"}

    async def get(self, path: str) -> Response:
        return await self.http.get(f"/api/v1{path}", headers=self.headers)

    async def post(self, path: str, **body: Any) -> Response:
        return await self.http.post(f"/api/v1{path}", headers=self.headers, json=body)

    async def act(self, game_id: str, action: str, **body: Any) -> Response:
        return await self.post(f"/games/{game_id}/{action}", action_id=str(uuid4()), **body)


async def sign_in(http: AsyncClient, telegram_id: int) -> Player:
    body = {"init_data": sign(fields(telegram_id))}
    response = await http.post("/api/v1/auth/telegram", json=body)
    assert response.status_code == 200, response.text
    return Player(http, response.json())


async def open_room(*players: Player) -> dict[str, Any]:
    """Open a room owned by the first player and let the others join."""
    room: dict[str, Any] = (await players[0].post("/rooms")).json()
    for player in players[1:]:
        room = (await player.post(f"/rooms/{room['id']}/join", code=room["code"])).json()
    return room


async def start_game(*players: Player) -> dict[str, Any]:
    room = await open_room(*players)
    response = await players[0].post(f"/rooms/{room['id']}/start")
    assert response.status_code == 200, response.text
    game: dict[str, Any] = response.json()
    return game


def error(response: Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]
