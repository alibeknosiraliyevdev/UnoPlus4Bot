from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.helpers import Player, error, fields, sign
from app.database import Sessions
from app.models import UserActivity
from app.services.audience import get_audience

SECRET = "test-secret-" * 4


async def login(http: AsyncClient, init_data: str) -> Response:
    return await http.post("/api/v1/auth/telegram", json={"init_data": init_data})


async def test_sign_in_returns_a_working_session(http: AsyncClient) -> None:
    data = fields(5, username="ali", photo_url="https://t.me/i/userpic/320/ali.jpg")

    response = await login(http, sign(data))

    body = response.json()
    assert body["user"]["name"] == "User5"
    assert (await Player(http, body).get("/users/me")).json() == body["user"]
    assert body["user"]["photo_url"].endswith("ali.jpg")


async def test_using_the_app_counts_as_activity_once_a_day(
    http: AsyncClient, db: AsyncSession
) -> None:
    player = Player(http, (await login(http, sign(fields(5)))).json())
    await player.get("/users/me")
    await player.get("/users/me")

    assert await db.scalar(select(func.count()).select_from(UserActivity)) == 1


async def test_signing_in_is_not_starting_the_bot(http: AsyncClient, sessions: Sessions) -> None:
    await login(http, sign(fields(5)))

    async with sessions() as db:
        audience = await get_audience(db)
    assert (audience.started.count, audience.only_app.count, audience.others.count) == (0, 1, 0)
    assert [user.telegram_id for user in audience.only_app.newest] == [5]


async def test_signing_in_again_keeps_the_account(http: AsyncClient) -> None:
    ids = {(await login(http, sign(fields(5)))).json()["user"]["id"] for _ in range(2)}

    assert len(ids) == 1


@pytest.mark.parametrize(
    "init_data",
    [
        "",
        "not a query string",
        "user=%7B%7D",
        sign(fields(5)).replace("User5", "User6"),
        sign(fields(5), token="654321:another-bots-token"),
        sign(fields(5, age=2 * 3600)),
        sign(fields(5, age=-3600)),
        sign(fields(5, is_bot=True)),
        sign({"auth_date": fields()["auth_date"]}),
        sign({**fields(), "user": "{broken}"}),
    ],
    ids=[
        "empty", "garbage", "unsigned", "changed", "other-bot", "old", "future", "bot", "no-user",
        "broken-user",
    ],
)  # fmt: skip
async def test_bad_init_data_is_rejected(http: AsyncClient, init_data: str) -> None:
    assert error(await login(http, init_data)) == (401, "unauthorized")


def token(secret: str = SECRET, algorithm: str = "HS256", **claims: object) -> str:
    valid = {"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}
    merged = {key: value for key, value in {**valid, **claims}.items() if value is not None}
    return jwt.encode(merged, secret, algorithm=algorithm)


@pytest.mark.parametrize(
    "authorization",
    [
        None,
        "Bearer garbage",
        "Basic dXNlcjpwYXNz",
        f"Bearer {token(secret='another-secret-' * 3)}",
        f"Bearer {token(exp=datetime.now(UTC) - timedelta(seconds=1))}",
        f"Bearer {token(exp=None)}",
        f"Bearer {token(sub='abc')}",
        f"Bearer {token(sub='999999999')}",
        f"Bearer {token(secret='', algorithm='none')}",
    ],
    ids=[
        "missing", "garbage", "basic", "forged", "expired", "endless", "bad-id", "unknown-user",
        "unsigned",
    ],
)  # fmt: skip
async def test_bad_sessions_are_rejected(http: AsyncClient, authorization: str | None) -> None:
    headers = {"Authorization": authorization} if authorization else {}

    response = await http.get("/api/v1/users/me", headers=headers)

    assert error(response) == (401, "unauthorized")


async def test_everything_but_signing_in_needs_a_session(http: AsyncClient) -> None:
    schema = (await http.get("/openapi.json")).json()
    identifier = "00000000-0000-0000-0000-000000000000"
    checked = 0
    for path, operations in schema["paths"].items():
        if path in ("/health", "/api/v1/auth/telegram"):
            continue
        url = path.format(room_id=identifier, game_id=identifier, code="X")
        for method in operations:
            response = await http.request(method, url, json={})
            assert error(response) == (401, "unauthorized"), path
            checked += 1

    assert checked >= 18
