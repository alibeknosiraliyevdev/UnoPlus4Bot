from uuid import uuid4

from conftest import FakeTelegram
from httpx2 import AsyncClient
from sqlalchemy import func, update

from api.helpers import Player, error, open_room, sign_in, start_game
from app.database import Sessions
from app.models import Game, GameRoom, GameStatus, RoomStatus


async def test_open_preview_join_and_read(players: list[Player], telegram: FakeTelegram) -> None:
    owner, guest, stranger = players
    telegram.has_main_web_app = True
    room = (await owner.post("/rooms")).json()
    assert room["invitation_link"] == f"https://t.me/TestUnoBot?startapp={room['code']}"
    assert (room["status"], room["mode"], room["active_game_id"]) == ("open", "private", None)
    assert (await owner.post("/rooms")).json()["id"] == room["id"]

    preview = (await guest.get(f"/rooms/by-code/{room['code'].lower()}")).json()
    assert (preview["id"], preview["player_count"]) == (room["id"], 1)
    assert preview["owner"]["id"] == owner.id
    assert "code" not in preview

    joined = (await guest.post(f"/rooms/{room['id']}/join", code=room["code"])).json()
    assert [(p["id"], p["seat"]) for p in joined["players"]] == [(owner.id, 0), (guest.id, 1)]
    assert (await guest.get(f"/rooms/{room['id']}")).json() == joined
    assert error(await stranger.get(f"/rooms/{room['id']}")) == (404, "room_not_found")


async def test_joining_needs_the_code_of_that_room(players: list[Player]) -> None:
    first, second, guest = players
    room, other = await open_room(first), await open_room(second)

    for room_id, code in [(room["id"], "WRONG"), (room["id"], other["code"])]:
        response = await guest.post(f"/rooms/{room_id}/join", code=code)
        assert error(response) == (404, "room_not_found")

    assert len((await second.get(f"/rooms/{other['id']}")).json()["players"]) == 1
    assert error(await guest.get("/rooms/by-code/WRONG")) == (404, "room_not_found")


async def test_owner_role_passes_on_and_an_empty_room_closes(players: list[Player]) -> None:
    owner, guest, late = players
    room = await open_room(owner, guest)
    path = f"/rooms/{room['id']}"

    assert (await owner.post(f"{path}/leave")).status_code == 204
    assert error(await owner.post(f"{path}/leave")) == (404, "room_not_found")
    assert error(await owner.get(path)) == (404, "room_not_found")
    assert (await guest.get(path)).json()["owner_id"] == guest.id

    await guest.post(f"{path}/leave")
    assert error(await late.post(f"{path}/join", code=room["code"])) == (409, "room_closed")


async def test_who_can_start(players: list[Player]) -> None:
    owner, guest, stranger = players
    room = await open_room(owner)
    path = f"/rooms/{room['id']}"
    assert error(await owner.post(f"{path}/start")) == (409, "not_enough_players")
    await guest.post(f"{path}/join", code=room["code"])
    assert error(await guest.post(f"{path}/start")) == (403, "not_room_owner")
    assert error(await stranger.post(f"{path}/start")) == (404, "room_not_found")
    assert error(await owner.post(f"/rooms/{uuid4()}/start")) == (404, "room_not_found")

    game = (await owner.post(f"{path}/start")).json()

    assert error(await owner.post(f"{path}/start")) == (409, "room_playing")
    assert error(await stranger.post(f"{path}/join", code=room["code"])) == (409, "room_playing")
    current = (await guest.get(path)).json()
    assert (current["status"], current["active_game_id"]) == ("playing", game["id"])


async def test_owner_removes_a_player_who_cannot_return(players: list[Player]) -> None:
    owner, guest, other = players
    room = await open_room(owner, guest, other)
    path = f"/rooms/{room['id']}"

    assert error(await guest.post(f"{path}/remove", user_id=other.id)) == (403, "not_room_owner")
    assert error(await owner.post(f"{path}/remove", user_id=owner.id)) == (
        404,
        "player_not_found",
    )
    assert (await owner.post(f"{path}/remove", user_id=guest.id)).status_code == 204

    state = (await owner.get(path)).json()
    assert [p["id"] for p in state["players"]] == [owner.id, other.id]
    assert error(await guest.get(path)) == (403, "removed_from_room")
    rejoin = await guest.post(f"{path}/join", code=room["code"])
    assert error(rejoin) == (403, "removed_from_room")
    assert error(await owner.post(f"{path}/remove", user_id=guest.id)) == (
        404,
        "player_not_found",
    )


async def test_nobody_is_removed_during_a_game_or_from_quick_play(
    players: list[Player], http: AsyncClient
) -> None:
    owner, guest, _ = players
    game = await start_game(owner, guest)
    playing = f"/rooms/{game['room_id']}/remove"
    assert error(await owner.post(playing, user_id=guest.id)) == (409, "room_playing")

    strangers = [await sign_in(http, number) for number in (7, 8)]
    quick = [(await s.post("/rooms/quick")).json() for s in strangers][-1]
    response = await strangers[0].post(f"/rooms/{quick['id']}/remove", user_id=strangers[1].id)
    assert error(response) == (403, "not_room_owner")


async def test_full_room(http: AsyncClient) -> None:
    people = [await sign_in(http, number) for number in range(1, 12)]
    room = await open_room(*people[:10])
    assert len(room["players"]) == 10

    response = await people[10].post(f"/rooms/{room['id']}/join", code=room["code"])

    assert error(response) == (409, "room_full")


async def test_leaving_during_a_game_forfeits_it(players: list[Player]) -> None:
    owner, second, third = players
    game = await start_game(*players)
    room, path = f"/rooms/{game['room_id']}", f"/games/{game['id']}"

    await owner.post(f"{room}/leave")
    assert error(await owner.get(path)) == (404, "game_not_found")
    state = (await second.get(path)).json()
    assert {p["id"] for p in state["players"]} == {second.id, third.id}
    assert state["results"] is None

    await third.post(f"{room}/leave")
    state = (await second.get(path)).json()
    assert [(r["user_id"], r["placement"]) for r in state["results"]] == [
        (second.id, 1),
        (third.id, 2),
        (owner.id, 3),
    ]
    assert (await second.get(room)).json()["status"] == "closed"
    assert (await owner.get("/users/me/stats")).json()["losses"] == 1


async def test_room_closes_when_nobody_is_left_to_play_again(
    players: list[Player], sessions: Sessions
) -> None:
    owner, second, third = players
    room = f"/rooms/{(await start_game(*players))['room_id']}"
    async with sessions.begin() as db:
        # As if the game had been played to its end.
        await db.execute(
            update(Game).values(
                status=GameStatus.FINISHED, finished_at=func.now(), decision_deadline=None
            )
        )
        await db.execute(update(GameRoom).values(status=RoomStatus.OPEN))

    # The other two can go on, and the room has a new owner.
    await owner.post(f"{room}/leave")
    state = (await second.get(room)).json()
    assert (state["status"], state["owner_id"]) == ("open", second.id)

    await second.post(f"{room}/leave")
    assert (await third.get(room)).json()["status"] == "closed"
    assert (await third.get("/rooms")).json() == []


async def test_my_rooms_lists_where_i_can_return(players: list[Player]) -> None:
    owner, guest, _ = players
    assert (await guest.get("/rooms")).json() == []
    own, joined = await open_room(guest), await open_room(owner, guest)

    rooms = (await guest.get("/rooms")).json()
    assert {room["id"] for room in rooms} == {own["id"], joined["id"]}

    await guest.post(f"/rooms/{joined['id']}/leave")
    assert [room["id"] for room in (await guest.get("/rooms")).json()] == [own["id"]]
