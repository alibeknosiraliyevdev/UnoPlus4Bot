from typing import Any

import pytest
from conftest import FakeTelegram
from httpx2 import AsyncClient

from api.helpers import Player, error, fields, sign, sign_in, start_game
from app.database import Sessions
from app.repositories.users import save_user
from app.services import audience

ADMIN = 99


@pytest.fixture
async def admin(http: AsyncClient) -> Player:
    return await sign_in(http, ADMIN)


async def add_user(
    sessions: Sessions, telegram_id: int, *, started_bot: bool = False, opened_app: bool = False
) -> int:
    async with sessions.begin() as db:
        user = await save_user(
            db,
            telegram_id=telegram_id,
            first_name=f"User{telegram_id}",
            last_name="Aliyev",
            username=None,
            started_bot=started_bot,
            opened_app=opened_app,
        )
        return user.id


def ids(page: dict[str, Any]) -> list[int]:
    return [user["telegram_id"] for user in page["users"]]


async def test_only_the_admin_sees_the_users(http: AsyncClient, telegram: FakeTelegram) -> None:
    body = {"init_data": sign(fields(1))}
    login = (await http.post("/api/v1/auth/telegram", json=body)).json()
    player = Player(http, login)

    assert login["is_admin"] is False
    assert error(await player.get("/admin/users")) == (403, "forbidden")
    assert error(await player.get("/admin/stats")) == (403, "forbidden")
    assert error(await player.post(f"/admin/users/{player.id}/link")) == (403, "forbidden")
    assert telegram.sent == []


async def test_the_statistics_of_the_last_days(http: AsyncClient, admin: Player) -> None:
    await start_game(await sign_in(http, 1), await sign_in(http, 2))

    week = (await admin.get("/admin/stats")).json()
    month = (await admin.get("/admin/stats?days=30")).json()

    today = week["days"][0]
    assert today == {"day": week["active_since"], "active": 3, "new": 3, "games": 1}
    assert (len(week["days"]), len(month["days"])) == (7, 30)
    assert (week["active"], week["users"]) == (3, 3)
    assert error(await admin.get("/admin/stats?days=1000")) == (422, "invalid_request")


async def test_people_are_listed_by_what_they_opened(
    http: AsyncClient, sessions: Sessions, admin: Player
) -> None:
    await add_user(sessions, 1, started_bot=True)
    await add_user(sessions, 2)
    await add_user(sessions, 3, opened_app=True)
    await add_user(sessions, 3, started_bot=True)  # came to the bot later
    await http.post("/api/v1/auth/telegram", json={"init_data": sign(fields(4, username="gani"))})

    started = (await admin.get("/admin/users")).json()
    only_app = (await admin.get("/admin/users?group=only_app")).json()
    others = (await admin.get("/admin/users?group=others")).json()

    assert started["counts"] == {"started": 2, "only_app": 2, "others": 1}
    assert [ids(page) for page in (started, only_app, others)] == [[3, 1], [4, ADMIN], [2]]
    assert started["users"][0]["name"] == "User3 Aliyev"
    assert only_app["users"][0]["username"] == "gani"


async def test_the_list_comes_in_pages(sessions: Sessions, admin: Player) -> None:
    for number in range(1, audience.PAGE_SIZE + 3):
        await add_user(sessions, number, started_bot=True)

    first = (await admin.get("/admin/users")).json()
    last_id = first["users"][-1]["id"]
    second = (await admin.get(f"/admin/users?before={last_id}")).json()

    assert len(first["users"]) == audience.PAGE_SIZE
    assert ids(second) == [2, 1]


async def test_the_bot_sends_a_link_to_someone_without_a_username(
    sessions: Sessions, admin: Player, telegram: FakeTelegram
) -> None:
    user_id = await add_user(sessions, 5, started_bot=True)

    assert (await admin.post(f"/admin/users/{user_id}/link")).status_code == 204

    [message] = telegram.sent
    assert message.chat_id == ADMIN
    assert message.text.startswith("User5 Aliyev\nID 5\n")
    assert message.entities
    [mention] = message.entities
    assert (mention.type, mention.offset, mention.length) == ("text_mention", 0, 12)
    assert mention.user and mention.user.id == 5


async def test_a_link_that_cannot_be_sent(
    sessions: Sessions, admin: Player, telegram: FakeTelegram
) -> None:
    user_id = await add_user(sessions, 5)
    assert error(await admin.post("/admin/users/999999999/link")) == (404, "user_not_found")

    telegram.blocked_by.add(ADMIN)
    assert error(await admin.post(f"/admin/users/{user_id}/link")) == (409, "link_not_sent")
