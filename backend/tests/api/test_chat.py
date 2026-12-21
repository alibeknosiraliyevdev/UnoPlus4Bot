import pytest
from sqlalchemy import func, select, update

from api.helpers import Player, error, open_room, start_game
from app.database import Sessions
from app.models import GameMessage, RoomMessage
from app.services.chat import MAX_MESSAGE_LENGTH, MAX_MESSAGES, PERIOD, SHOWN_MESSAGES


async def count_messages(sessions: Sessions) -> int:
    async with sessions() as db:
        return await db.scalar(select(func.count()).select_from(GameMessage)) or 0


async def forget_time(sessions: Sessions) -> None:
    """Make all messages older than the period in which they are counted."""
    async with sessions.begin() as db:
        await db.execute(update(GameMessage).values(created_at=GameMessage.created_at - PERIOD))


async def test_players_see_each_others_messages(players: list[Player]) -> None:
    ali, vali, _ = players
    game = await start_game(*players)
    assert game["messages"] == []

    for player, text in ((ali, "  Salom!  "), (vali, "\U0001f602")):
        response = await player.post(f"/games/{game['id']}/messages", text=text)
        assert (response.status_code, response.content) == (204, b"")

    for player in players:
        state = (await player.get(f"/games/{game['id']}")).json()
        assert [(m["user_id"], m["name"], m["text"]) for m in state["messages"]] == [
            (ali.id, "User1", "Salom!"),
            (vali.id, "User2", "\U0001f602"),
        ]
        # A message is not a move.
        assert (state["version"], state["decision"]) == (game["version"], game["decision"])


@pytest.mark.parametrize("text", ["", "   ", "a" * (MAX_MESSAGE_LENGTH + 1), "a\x00b"])
async def test_unusable_messages_are_refused(players: list[Player], text: str) -> None:
    game = await start_game(*players)

    response = await players[0].post(f"/games/{game['id']}/messages", text=text)

    assert error(response) == (422, "invalid_request")


async def test_only_players_of_the_game_can_write(players: list[Player]) -> None:
    ali, vali, outsider = players
    game = await start_game(ali, vali)

    response = await outsider.post(f"/games/{game['id']}/messages", text="Salom")

    assert error(response) == (404, "game_not_found")


async def test_one_player_cannot_flood_the_others(
    players: list[Player], sessions: Sessions
) -> None:
    ali, vali, _ = players
    path = f"/games/{(await start_game(*players))['id']}"
    for number in range(MAX_MESSAGES):
        assert (await ali.post(f"{path}/messages", text=str(number))).status_code == 204

    assert error(await ali.post(f"{path}/messages", text="yana")) == (429, "too_many_messages")
    assert (await vali.post(f"{path}/messages", text="Salom")).status_code == 204

    await forget_time(sessions)
    assert (await ali.post(f"{path}/messages", text="yana")).status_code == 204


async def test_only_the_newest_messages_are_sent(players: list[Player], sessions: Sessions) -> None:
    game = await start_game(*players)
    async with sessions.begin() as db:
        for number in range(SHOWN_MESSAGES + 2):
            db.add(GameMessage(game_id=game["id"], user_id=players[0].id, text=str(number)))
            await db.flush()

    messages = (await players[1].get(f"/games/{game['id']}")).json()["messages"]

    assert [m["text"] for m in messages] == [str(n) for n in range(2, SHOWN_MESSAGES + 2)]


async def test_messages_are_deleted_when_the_game_ends(
    players: list[Player], sessions: Sessions
) -> None:
    ali, vali, _ = players
    game = await start_game(ali, vali)
    path = f"/games/{game['id']}"
    await ali.post(f"{path}/messages", text="Salom")
    assert await count_messages(sessions) == 1

    await ali.post(f"/rooms/{game['room_id']}/leave")

    assert await count_messages(sessions) == 0
    assert (await vali.get(path)).json()["messages"] == []
    assert error(await vali.post(f"{path}/messages", text="Rahmat")) == (409, "game_finished")


# Waiting in a room


async def test_players_write_to_each_other_while_waiting(
    players: list[Player], sessions: Sessions
) -> None:
    ali, vali, outsider = players
    room = await open_room(ali, vali)
    path = f"/rooms/{room['id']}"
    assert room["messages"] == []

    assert (await ali.post(f"{path}/messages", text=" Salom! ")).status_code == 204
    await vali.post(f"{path}/messages", text="\U0001f44d")

    seen = (await vali.get(path)).json()["messages"]
    assert [(m["user_id"], m["name"], m["text"]) for m in seen] == [
        (ali.id, "User1", "Salom!"),
        (vali.id, "User2", "\U0001f44d"),
    ]
    assert error(await outsider.post(f"{path}/messages", text="Hey")) == (404, "room_not_found")
    assert error(await ali.post(f"{path}/messages", text="")) == (422, "invalid_request")

    # The game has its own chat, and the room's is kept for after the game.
    game = (await ali.post(f"{path}/start")).json()
    assert game["messages"] == []
    assert error(await ali.post(f"{path}/messages", text="Hey")) == (409, "room_playing")

    await vali.post(f"{path}/leave")
    async with sessions() as db:
        assert await db.scalar(select(func.count()).select_from(RoomMessage)) == 0


async def test_one_player_cannot_flood_the_room(players: list[Player], sessions: Sessions) -> None:
    ali, vali, _ = players
    path = f"/rooms/{(await open_room(ali, vali))['id']}"
    for number in range(MAX_MESSAGES):
        assert (await ali.post(f"{path}/messages", text=str(number))).status_code == 204

    assert error(await ali.post(f"{path}/messages", text="yana")) == (429, "too_many_messages")
    assert (await vali.post(f"{path}/messages", text="Salom")).status_code == 204
    async with sessions.begin() as db:
        await db.execute(update(RoomMessage).values(created_at=RoomMessage.created_at - PERIOD))
    assert (await ali.post(f"{path}/messages", text="yana")).status_code == 204


async def test_a_removed_player_cannot_write(players: list[Player]) -> None:
    ali, vali, _ = players
    path = f"/rooms/{(await open_room(ali, vali))['id']}"
    await ali.post(f"{path}/remove", user_id=vali.id)

    assert error(await vali.post(f"{path}/messages", text="Hey")) == (403, "removed_from_room")
