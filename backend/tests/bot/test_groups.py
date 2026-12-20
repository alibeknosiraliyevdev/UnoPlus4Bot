"""Rooms that belong to a Telegram group."""

from datetime import UTC, datetime

import pytest
from aiogram import Bot
from aiogram.types import (
    Chat,
    ChatMember,
    ChatMemberBanned,
    ChatMemberLeft,
    ChatMemberRestricted,
    Message,
    Update,
    User,
)
from conftest import FakeTelegram
from sqlalchemy import update

from app.bot import texts
from app.database import Sessions
from app.models import GameRoom, RoomStatus
from app.services.errors import RoomErrorCode
from bot.test_handlers import ALI, GROUP, VALI, Client, find_code

NOW = datetime.now(UTC)
PERSON = User(id=VALI, is_bot=False, first_name="User")
NOT_MEMBER = texts.JOIN_ERRORS[RoomErrorCode.NOT_GROUP_MEMBER]
UNKNOWN = texts.JOIN_ERRORS[RoomErrorCode.MEMBERSHIP_UNKNOWN]


def restricted(is_member: bool) -> ChatMemberRestricted:
    rights = {name: False for name in ChatMemberRestricted.model_fields if name.startswith("can_")}
    return ChatMemberRestricted.model_validate(
        {"user": PERSON, "is_member": is_member, "until_date": NOW, **rights}
    )


@pytest.fixture
def client(bot: Bot, telegram: FakeTelegram, sessions: Sessions) -> Client:
    return Client(bot, telegram, sessions)


async def open_room(client: Client) -> str:
    [(_, text)] = await client.send(ALI, "/uno", group=True)
    return find_code(text)


@pytest.mark.parametrize(
    ("member", "reply"),
    [
        (ChatMemberLeft(user=PERSON), NOT_MEMBER),
        (ChatMemberBanned(user=PERSON, until_date=NOW), NOT_MEMBER),
        (restricted(is_member=False), NOT_MEMBER),
        ("user not found", NOT_MEMBER),
        ("PARTICIPANT_ID_INVALID", NOT_MEMBER),
        ("member list is inaccessible", UNKNOWN),
        ("chat not found", UNKNOWN),
    ],
)
async def test_outsiders_cannot_join(
    client: Client, telegram: FakeTelegram, member: ChatMember | str, reply: str
) -> None:
    code = await open_room(client)
    telegram.group_members[VALI] = member

    assert await client.send(VALI, f"/start {code}") == [(VALI, reply)]


async def test_muted_members_can_join(client: Client, telegram: FakeTelegram) -> None:
    code = await open_room(client)
    telegram.group_members[VALI] = restricted(is_member=True)

    [(_, reply), _] = await client.send(VALI, f"/start {code}")

    assert "2/10" in reply


async def test_seated_players_are_not_checked_again(client: Client, telegram: FakeTelegram) -> None:
    code = await open_room(client)
    await client.send(VALI, f"/start {code}")
    telegram.group_members[VALI] = "chat not found"

    [(_, reply)] = await client.send(VALI, f"/start {code}")

    assert "allaqachon" in reply


async def test_private_rooms_are_open_to_everyone_with_the_link(
    client: Client, telegram: FakeTelegram
) -> None:
    [(_, text)] = await client.send(ALI, "/uno")
    telegram.group_members[VALI] = ChatMemberLeft(user=PERSON)

    assert "2/10" in (await client.send(VALI, f"/start {find_code(text)}"))[0][1]


async def test_command_during_a_game(client: Client, sessions: Sessions) -> None:
    await open_room(client)
    async with sessions.begin() as db:
        await db.execute(update(GameRoom).values(status=RoomStatus.PLAYING))

    [(_, text)] = await client.send(VALI, "/uno", group=True)

    assert text == "Hozir o'yin ketmoqda. O'yinchilar: 1/10"


async def test_room_follows_a_group_that_gets_a_new_id(client: Client) -> None:
    code = await open_room(client)
    upgrade = Message(
        message_id=1,
        date=NOW,
        chat=Chat(id=GROUP, type="group"),
        migrate_to_chat_id=GROUP - 1,
    )

    await client.dispatcher.feed_update(client.bot, Update(update_id=2, message=upgrade))

    assert client.telegram.sent[-1].chat_id == GROUP  # nothing new was said
    _, announcement = await client.send(VALI, f"/start {code}")
    assert announcement[0] == GROUP - 1
