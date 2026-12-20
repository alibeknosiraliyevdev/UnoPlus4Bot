import pytest
from aiogram import Bot
from conftest import FakeTelegram

from app.bot import texts
from app.database import Sessions
from app.services.complaints import HOURLY_LIMIT, MAX_COMPLAINT_LENGTH
from bot.test_handlers import ADMIN, ALI, GROUP, VALI, Client


@pytest.fixture
def client(bot: Bot, telegram: FakeTelegram, sessions: Sessions) -> Client:
    return Client(bot, telegram, sessions)


async def complain(client: Client, sender: int, text: str) -> list[tuple[object, str]]:
    await client.send(sender, texts.COMPLAINT_BUTTON)
    return await client.send(sender, text)


async def test_complaint_reaches_the_admin(client: Client) -> None:
    await client.send(ALI, "/start")
    assert client.menu_button() == texts.COMPLAINT_BUTTON

    assert await client.send(ALI, texts.COMPLAINT_BUTTON) == [(ALI, texts.WRITE_COMPLAINT)]
    assert client.menu_button() == texts.CANCEL_BUTTON

    reply, received = await client.send(ALI, "Vali <b>aldayapti</b>")

    assert reply == (ALI, texts.COMPLAINT_ACCEPTED)
    assert received[0] == ADMIN
    assert "Kimdan: User11 (ID 11)\n\nVali <b>aldayapti</b>" in received[1]
    # What they write next is not a complaint.
    assert await client.send(ALI, "salom") == []


async def test_the_command_works_like_the_button(client: Client) -> None:
    assert await client.send(ALI, "/complaint") == [(ALI, texts.WRITE_COMPLAINT)]
    replies = await client.send(ALI, "/complaint", group=True)
    assert replies == [(GROUP, texts.COMPLAIN_IN_PRIVATE)]


async def test_changing_ones_mind(client: Client) -> None:
    await client.send(ALI, texts.COMPLAINT_BUTTON)
    assert await client.send(ALI, texts.CANCEL_BUTTON) == [(ALI, texts.COMPLAINT_CANCELLED)]
    assert client.menu_button() == texts.COMPLAINT_BUTTON
    assert await client.send(ALI, "salom") == []

    await client.send(ALI, texts.COMPLAINT_BUTTON)
    assert await client.send(ALI, "/help") == [(ALI, texts.HELP)]
    assert await client.send(ALI, "salom") == []


async def test_unsuitable_complaints_can_be_written_again(client: Client) -> None:
    await client.send(ALI, texts.COMPLAINT_BUTTON)

    assert await client.send(ALI, None) == [(ALI, texts.COMPLAINT_NOT_TEXT)]
    too_long = "a" * (MAX_COMPLAINT_LENGTH + 1)
    assert await client.send(ALI, too_long) == [(ALI, texts.COMPLAINT_TOO_LONG)]

    assert len(await client.send(ALI, too_long[1:])) == 2


async def test_one_person_cannot_flood_the_admin(client: Client) -> None:
    for number in range(HOURLY_LIMIT):
        assert len(await complain(client, ALI, f"shikoyat {number}")) == 2

    assert await complain(client, ALI, "yana") == [(ALI, texts.TOO_MANY_COMPLAINTS)]
    assert len(await complain(client, VALI, "menda ham bor")) == 2


async def test_undelivered_complaints_are_kept_for_the_admin(
    client: Client, telegram: FakeTelegram
) -> None:
    assert await client.send(ADMIN, "/complaints") == [(ADMIN, texts.NO_COMPLAINTS)]
    telegram.blocked_by.add(ADMIN)
    assert await complain(client, ALI, "birinchi") == [(ALI, texts.COMPLAINT_ACCEPTED)]
    await complain(client, VALI, "ikkinchi")
    telegram.blocked_by.clear()

    first, second = await client.send(ADMIN, "/complaints")

    assert first[1].endswith("birinchi")
    assert second[1].endswith("ikkinchi")


async def test_only_the_admin_can_read_complaints(client: Client) -> None:
    await complain(client, ALI, "sir")

    assert await client.send(VALI, "/complaints") == []
    assert await client.send(ADMIN, "/complaints", group=True) == []
    assert await client.send(VALI, "/help") == [(VALI, texts.HELP)]
    assert await client.send(ADMIN, "/help") == [(ADMIN, texts.HELP + texts.ADMIN_HELP)]


async def test_works_without_an_admin(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    client = Client(bot, telegram, sessions)
    client.dispatcher["admin_id"] = None

    assert await complain(client, ALI, "salom") == [(ALI, texts.COMPLAINT_ACCEPTED)]
    assert "ADMIN_ID is not set" in caplog.text
