"""Messages in Telegram about what happens in the app."""

import asyncio
from random import Random
from typing import Any

import pytest
from aiogram import Bot
from aiogram.types import ChatMemberLeft, InlineKeyboardMarkup, User
from conftest import FakeTelegram
from sqlalchemy import func, select, update

from api.helpers import Player, error, open_room, start_game
from api.test_clock import expire_turns, finish_waiting, quick_play
from api.test_games import take_turn
from app.bot import texts
from app.database import Sessions
from app.models import GameNotice, GameRoom, RoomStatus
from app.realtime.clock import tick
from app.realtime.notices import run_notices, send_next_notice
from app.services.games import MAX_IDLE_ROUNDS
from app.services.rooms import open_group_room

GROUP = -1001234567890


async def collect(sessions: Sessions, bot: Bot, telegram: FakeTelegram) -> list[tuple[object, str]]:
    """Send everything that waits and return (chat, text) pairs."""
    telegram.sent.clear()
    while await send_next_notice(sessions, bot):
        pass
    return [(message.chat_id, message.text) for message in telegram.sent]


def button(telegram: FakeTelegram) -> tuple[str, str | None]:
    markup = telegram.sent[-1].reply_markup
    assert isinstance(markup, InlineKeyboardMarkup)
    return markup.inline_keyboard[0][0].text, markup.inline_keyboard[0][0].url


async def open_group(sessions: Sessions, *players: Player) -> dict[str, Any]:
    """Open a room with /uno in a group and let the others join it in the app."""
    async with sessions.begin() as db:
        info = await open_group_room(db, players[0].id, GROUP)
    for player in players[1:]:
        response = await player.post(f"/rooms/{info.room.id}/join", code=info.code)
        assert response.status_code == 200, response.text
    room: dict[str, Any] = (await players[0].get(f"/rooms/{info.room.id}")).json()
    return room


async def test_private_game(
    players: list[Player], sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    owner, _, third = players
    game = await start_game(*players)
    started = "O'yin boshlandi! Omad!\nO'ynayotganlar: User1, User2, User3"

    # Telegram IDs are 1, 2 and 3. The one who started the game is in the app.
    assert await collect(sessions, bot, telegram) == [(2, started), (3, started)]
    assert button(telegram)[0] == texts.PLAY_BUTTON
    assert await collect(sessions, bot, telegram) == []

    await owner.post(f"/rooms/{game['room_id']}/leave")
    await third.post(f"/rooms/{game['room_id']}/leave")
    telegram.blocked_by.add(3)
    messages = await collect(sessions, bot, telegram)
    assert [chat for chat, _ in messages] == [2, 1]
    assert messages[0][1].startswith("O'yin tugadi! G'olib: User2 (+")
    assert messages[0][1].endswith(f"1. User2\n2. User3\n3. User1\n\n{texts.NEW_GAME}")
    assert telegram.sent[-1].reply_markup is None


async def test_group_game_is_announced_in_the_group(
    players: list[Player], sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    opener, guest, _ = players
    room = await open_group(sessions, opener, guest)
    assert [(m.chat_id, m.text) for m in telegram.sent] == [
        (GROUP, "User2 xonaga qo'shildi. O'yinchilar: 2/10")
    ]

    # The person who opened the room may be away.
    assert (await guest.post(f"/rooms/{room['id']}/start")).status_code == 200
    [(chat, text)] = await collect(sessions, bot, telegram)
    assert (chat, text) == (GROUP, "O'yin boshlandi! Omad!\nO'ynayotganlar: User1, User2")
    assert button(telegram) == (texts.PLAY_BUTTON, room["invitation_link"])

    await opener.post(f"/rooms/{room['id']}/leave")
    [(chat, text)] = await collect(sessions, bot, telegram)
    assert chat == GROUP
    assert "G'olib: User2" in text


async def test_group_can_play_again(
    players: list[Player], sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    people = {player.id: player for player in players}
    room = await open_group(sessions, *players)
    start = f"/rooms/{room['id']}/start"
    game = (await players[0].post(start)).json()
    rng = Random(1)
    while not game["results"]:
        game = await take_turn(people[game["current_player_id"]], rng, game["id"])

    [(chat, text)] = await collect(sessions, bot, telegram)
    assert chat == GROUP
    assert "G'olib" in text and texts.NEW_GAME not in text
    assert button(telegram) == (texts.PLAY_AGAIN_BUTTON, room["invitation_link"])

    # /uno leads to the same room, and anyone there can start the next game.
    async with sessions.begin() as db:
        assert str((await open_group_room(db, players[1].id, GROUP)).room.id) == room["id"]
    assert (await players[2].post(start)).json()["id"] != game["id"]


async def test_group_rooms_refuse_outsiders(
    players: list[Player], sessions: Sessions, telegram: FakeTelegram
) -> None:
    opener, outsider, _ = players
    room = await open_group(sessions, opener)
    path = f"/rooms/{room['id']}/join"

    person = User(id=2, is_bot=False, first_name="User2")
    telegram.group_members[2] = ChatMemberLeft(user=person)
    assert error(await outsider.post(path, code=room["code"])) == (403, "not_group_member")
    telegram.group_members[2] = "member list is inaccessible"
    assert error(await outsider.post(path, code=room["code"])) == (409, "membership_unknown")

    assert len((await opener.get(f"/rooms/{room['id']}")).json()["players"]) == 1
    assert telegram.sent == []


async def test_owner_hears_who_joined(players: list[Player], telegram: FakeTelegram) -> None:
    room = await open_room(*players[:2])
    await players[1].post(f"/rooms/{room['id']}/join", code=room["code"])

    assert [(m.chat_id, m.text) for m in telegram.sent] == [
        (1, "User2 xonaga qo'shildi. O'yinchilar: 2/10")
    ]


async def test_stopped_game(
    players: list[Player], sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    await start_game(*players[:2])
    for _ in range(MAX_IDLE_ROUNDS * 2 + 1):
        await expire_turns(sessions)
        await tick(sessions)

    # Its start was never announced, and is no longer news.
    messages = await collect(sessions, bot, telegram)
    assert messages == [(1, texts.GAME_ABORTED), (2, texts.GAME_ABORTED)]


async def test_quick_games_are_not_announced(
    players: list[Player], sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    await quick_play(players[0])
    room = await quick_play(players[1])
    await finish_waiting(sessions)
    await tick(sessions)
    await players[0].post(f"/rooms/{room['id']}/leave")

    assert await collect(sessions, bot, telegram) == []


async def test_closed_rooms_get_no_button(
    players: list[Player], sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    game = await start_game(*players[:2])
    for player in players[:2]:
        await player.post(f"/rooms/{game['room_id']}/leave")

    assert len(await collect(sessions, bot, telegram)) == 2
    assert telegram.sent[0].reply_markup is None


async def test_notices_go_out_by_themselves(
    players: list[Player],
    sessions: Sessions,
    bot: Bot,
    telegram: FakeTelegram,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr("app.realtime.notices.PAUSE_SECONDS", 0)
    await start_game(*players[:2])
    telegram.sent.clear()
    failures = iter([OSError("secret address")])

    async def flaky(sessions: Sessions, bot: Bot) -> bool:
        for failure in failures:
            raise failure
        return await send_next_notice(sessions, bot)

    monkeypatch.setattr("app.realtime.notices.send_next_notice", flaky)
    job = asyncio.create_task(run_notices(sessions, bot))
    async with asyncio.timeout(3):
        while not telegram.sent:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    job.cancel()
    await asyncio.gather(job, return_exceptions=True)

    assert [m.chat_id for m in telegram.sent] == [2]
    assert "OSError" in caplog.text
    assert "secret address" not in caplog.text


async def test_several_processes_send_each_notice_once(
    crowd: list[Player], committed_sessions: Sessions, bot: Bot, telegram: FakeTelegram
) -> None:
    for first in range(0, 6, 2):
        await start_game(*crowd[first : first + 2])
    telegram.sent.clear()

    async def send_all() -> None:
        while await send_next_notice(committed_sessions, bot):
            pass

    await asyncio.gather(*(send_all() for _ in range(4)))

    assert sorted(str(m.chat_id) for m in telegram.sent) == ["2", "4", "6"]
    async with committed_sessions() as db:
        assert await db.scalar(select(func.count()).select_from(GameNotice)) == 0


async def test_rooms_nobody_uses_are_closed(players: list[Player], sessions: Sessions) -> None:
    old, fresh = await open_room(players[0]), await open_room(players[1])
    playing = await start_game(players[2], players[0])
    async with sessions.begin() as db:
        await db.execute(
            update(GameRoom)
            .where(GameRoom.id != fresh["id"])
            .values(updated_at=func.now() - func.make_interval(0, 0, 0, 0, 13))
        )

    await tick(sessions)

    async def status(player: Player, room_id: str) -> str:
        return str((await player.get(f"/rooms/{room_id}")).json()["status"])

    assert await status(players[0], old["id"]) == "closed"
    assert await status(players[1], fresh["id"]) == "open"
    assert await status(players[2], playing["room_id"]) == "playing"
    assert (await players[0].post("/rooms")).json()["id"] != old["id"]


async def test_played_rooms_do_not_wait_long(players: list[Player], sessions: Sessions) -> None:
    played, waiting = await start_game(*players[:2]), await open_room(players[2])

    async def pass_minutes(minutes: int) -> None:
        async with sessions.begin() as db:
            await db.execute(
                update(GameRoom).values(
                    status=RoomStatus.OPEN,
                    updated_at=func.now() - func.make_interval(0, 0, 0, 0, 0, minutes),
                )
            )
        await tick(sessions)

    async def is_open(player: Player, room_id: str) -> bool:
        return bool((await player.get(f"/rooms/{room_id}")).json()["status"] == "open")

    await pass_minutes(9)
    assert await is_open(players[0], played["room_id"])
    await pass_minutes(11)
    assert not await is_open(players[0], played["room_id"])
    assert await is_open(players[2], waiting["id"])
