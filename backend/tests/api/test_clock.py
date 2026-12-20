"""What happens without anyone asking, and quick play, which depends on it."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select, update

from api.helpers import Player, error, open_room, sign_in, start_game
from api.test_games import by_turn, go_out, settle_first_card
from app.database import Sessions
from app.game_engine import Event, Phase, UnoGame
from app.models import Game, GameHistory, GamePlayer, GameResult, GameRoom, GameStatus
from app.realtime.clock import run_clock, tick
from app.services.games import MAX_IDLE_ROUNDS, MAX_MISSED_TURNS

LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)


async def expire_turns(sessions: Sessions) -> None:
    async with sessions.begin() as db:
        await db.execute(
            update(Game).where(Game.status == GameStatus.ACTIVE).values(decision_deadline=LONG_AGO)
        )


async def finish_waiting(sessions: Sessions) -> None:
    async with sessions.begin() as db:
        await db.execute(
            update(GameRoom).where(GameRoom.starts_at.is_not(None)).values(starts_at=LONG_AGO)
        )


async def quick_play(player: Player) -> dict[str, Any]:
    response = await player.post("/rooms/quick")
    assert response.status_code == 200, response.text
    room: dict[str, Any] = response.json()
    return room


# Turns


async def test_only_expired_turns_pass(players: list[Player], sessions: Sessions) -> None:
    game = await start_game(*players)
    path = f"/games/{game['id']}"

    await tick(sessions)
    assert (await players[0].get(path)).json()["version"] == game["version"]

    await expire_turns(sessions)
    await tick(sessions)
    await tick(sessions)
    async with sessions() as db:
        timeouts = select(func.count()).where(GameHistory.event_type == "timeout")
        assert await db.scalar(timeouts) == 1


@pytest.mark.parametrize("phase", [Phase.PLAY, Phase.CHOOSE_COLOR])
async def test_a_game_without_players_is_stopped(
    players: list[Player], sessions: Sessions, monkeypatch: pytest.MonkeyPatch, phase: Phase
) -> None:
    deal = UnoGame.start

    def start(ids: list[int]) -> tuple[UnoGame, list[Event]]:
        while (dealt := deal(ids))[0].phase is not phase:
            pass
        return dealt

    monkeypatch.setattr(UnoGame, "start", start)
    game = await start_game(*players)
    path = f"/games/{game['id']}"
    for _ in range(MAX_IDLE_ROUNDS * len(players)):
        await expire_turns(sessions)
        await tick(sessions)
    assert (await players[0].get(path)).status_code == 200

    await expire_turns(sessions)
    await tick(sessions)

    assert error(await players[0].get(path)) == (409, "game_aborted")
    assert error(await players[0].act(game["id"], "draw")) == (409, "game_aborted")
    assert (await players[0].get("/users/me/stats")).json()["games_played"] == 0
    async with sessions() as db:
        assert await db.scalar(select(func.count()).select_from(GameResult)) == 0
    assert error(await players[0].post(f"/rooms/{game['room_id']}/start")) == (409, "room_closed")


async def test_a_won_game_ends_with_results_when_the_others_are_gone(
    players: list[Player], sessions: Sessions
) -> None:
    game = await settle_first_card(await start_game(*players), players)
    _, winner = by_turn(game, players)
    await go_out(sessions, game["id"], winner.id)

    for _ in range(MAX_MISSED_TURNS * 2):
        await expire_turns(sessions)
        await tick(sessions)

    results = (await winner.get(f"/games/{game['id']}")).json()["results"]
    assert (results[0]["user_id"], len(results)) == (winner.id, 3)
    assert (await winner.get("/users/me/stats")).json()["wins"] == 1


async def test_one_action_keeps_the_game_going(players: list[Player], sessions: Sessions) -> None:
    game = await start_game(*players)
    for _ in range(MAX_IDLE_ROUNDS * len(players)):
        await expire_turns(sessions)
        await tick(sessions)
    state = (await players[0].get(f"/games/{game['id']}")).json()
    current = next(p for p in players if p.id == state["current_player_id"])
    action = "choose-color" if state["phase"] == "choose_color" else "draw"
    assert (await current.act(game["id"], action, color="red")).status_code == 200

    await expire_turns(sessions)
    await tick(sessions)

    state = (await current.get(f"/games/{game['id']}")).json()
    assert state["results"] is None


async def act_somehow(player: Player, game: dict[str, Any]) -> dict[str, Any]:
    action = {"choose_color": "choose-color", "after_draw": "pass"}
    response = await player.act(game["id"], action.get(game["phase"], "draw"), color="red")
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()
    return state


async def play_without(
    absent: Player, present: Player, game: dict[str, Any], sessions: Sessions, turns: int
) -> dict[str, Any]:
    """Let one player miss turns while the other keeps playing. Return the other's view."""
    missed = 0
    while missed < turns:
        game = (await present.get(f"/games/{game['id']}")).json()
        if game["current_player_id"] == present.id:
            await act_somehow(present, game)
        else:
            await expire_turns(sessions)
            await tick(sessions)
            # Choosing the first color is not a turn of its own.
            missed += game["phase"] != "choose_color"
    state: dict[str, Any] = (await present.get(f"/games/{game['id']}")).json()
    return state


async def test_missing_three_turns_in_a_row_loses_the_game(
    players: list[Player], sessions: Sessions
) -> None:
    absent, present, _ = players
    game = await start_game(absent, present)

    state = await play_without(absent, present, game, sessions, MAX_MISSED_TURNS - 1)
    assert state["results"] is None
    state = await play_without(absent, present, game, sessions, 1)

    assert [r["user_id"] for r in state["results"]] == [present.id, absent.id]
    assert error(await absent.get(f"/games/{game['id']}")) == (404, "game_not_found")
    assert (await absent.get("/users/me/stats")).json()["losses"] == 1
    room = (await present.get(f"/rooms/{game['room_id']}")).json()
    assert ([p["id"] for p in room["players"]], room["owner_id"]) == ([present.id], present.id)


async def test_coming_back_in_time_starts_the_count_again(
    players: list[Player], sessions: Sessions
) -> None:
    absent, present, _ = players
    game = await start_game(absent, present)
    await play_without(absent, present, game, sessions, MAX_MISSED_TURNS - 1)
    while (state := (await present.get(f"/games/{game['id']}")).json())[
        "current_player_id"
    ] == present.id:
        await act_somehow(present, state)
    await act_somehow(absent, (await absent.get(f"/games/{game['id']}")).json())

    state = await play_without(absent, present, game, sessions, MAX_MISSED_TURNS - 1)

    assert state["results"] is None


async def test_a_broken_game_does_not_stop_the_others(
    http: AsyncClient, sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    people = [await sign_in(http, number) for number in range(1, 5)]
    broken, healthy = await start_game(*people[:2]), await start_game(*people[2:])
    await expire_turns(sessions)
    async with sessions.begin() as db:
        game = await db.get_one(Game, UUID(broken["id"]))
        game.snapshot = {}

    await tick(sessions)

    state = (await people[2].get(f"/games/{healthy['id']}")).json()
    assert state["version"] == healthy["version"] + 1
    assert "The clock failed" in caplog.text


async def test_the_clock_survives_losing_the_database(
    sessions: Sessions, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    calls = 0
    enough = asyncio.Event()

    async def failing_tick(_: Sessions) -> None:
        nonlocal calls
        calls += 1
        if calls == 3:
            enough.set()
        raise OSError("secret address")

    monkeypatch.setattr("app.realtime.clock.tick", failing_tick)
    monkeypatch.setattr("app.realtime.clock.TICK_SECONDS", 0)
    clock = asyncio.create_task(run_clock(sessions))
    async with asyncio.timeout(1):
        await enough.wait()
    clock.cancel()

    assert "OSError" in caplog.text
    assert "secret address" not in caplog.text


# Quick play


async def test_quick_players_meet_and_the_game_starts_by_itself(
    players: list[Player], sessions: Sessions
) -> None:
    first, second, third = players
    room = await quick_play(first)
    assert (room["mode"], room["starts_in"], len(room["players"])) == ("quick", None, 1)
    await tick(sessions)

    room = await quick_play(second)
    assert len(room["players"]) == 2
    assert 13 < room["starts_in"] <= 15
    # Asking again changes nothing.
    assert (await quick_play(second))["id"] == room["id"]
    await tick(sessions)
    assert (await first.get(f"/rooms/{room['id']}")).json()["active_game_id"] is None

    await finish_waiting(sessions)
    await tick(sessions)
    playing = (await first.get(f"/rooms/{room['id']}")).json()
    assert (playing["status"], playing["starts_in"]) == ("playing", None)
    game = (await second.get(f"/games/{playing['active_game_id']}")).json()
    assert [p["id"] for p in game["players"]] == [first.id, second.id]
    assert (await quick_play(first))["active_game_id"] == game["id"]
    assert (await quick_play(third))["id"] != room["id"]

    # The room is for one game.
    await first.post(f"/rooms/{room['id']}/leave")
    assert (await second.get(f"/games/{game['id']}")).json()["results"][0]["user_id"] == second.id
    assert (await second.get(f"/rooms/{room['id']}")).json()["status"] == "closed"
    assert (await second.get("/users/me/stats")).json()["wins"] == 1
    assert (await quick_play(second))["id"] != room["id"]


async def test_quick_rooms_have_no_start_button(players: list[Player]) -> None:
    await quick_play(players[0])
    room = await quick_play(players[1])

    response = await players[0].post(f"/rooms/{room['id']}/start")

    assert error(response) == (403, "not_room_owner")


async def test_the_countdown_stops_when_one_player_is_left(players: list[Player]) -> None:
    await quick_play(players[0])
    room = await quick_play(players[1])

    await players[0].post(f"/rooms/{room['id']}/leave")
    assert (await players[1].get(f"/rooms/{room['id']}")).json()["starts_in"] is None

    assert (await quick_play(players[2]))["starts_in"] > 13


async def test_a_full_quick_room_starts_at_once(http: AsyncClient, sessions: Sessions) -> None:
    people = [await sign_in(http, number) for number in range(1, 12)]
    rooms = [await quick_play(player) for player in people]
    assert len({room["id"] for room in rooms[:10]}) == 1
    assert rooms[9]["starts_in"] == 0
    assert rooms[10]["id"] != rooms[0]["id"]

    await tick(sessions)

    room = (await people[0].get(f"/rooms/{rooms[0]['id']}")).json()
    assert room["status"] == "playing"


async def test_people_who_closed_the_app_lose_their_seat(
    players: list[Player], sessions: Sessions
) -> None:
    gone, present, _ = players
    await quick_play(gone)
    room = await quick_play(present)
    private = await open_room(gone)
    async with sessions.begin() as db:
        await db.execute(
            update(GamePlayer)
            .where(GamePlayer.user_id == gone.id)
            .values(last_seen_at=datetime.now(UTC) - timedelta(seconds=26))
        )
    await finish_waiting(sessions)

    await tick(sessions)

    state = (await present.get(f"/rooms/{room['id']}")).json()
    assert [p["id"] for p in state["players"]] == [present.id]
    assert (state["status"], state["starts_in"], state["owner_id"]) == ("open", None, present.id)
    # Rooms with friends may wait for as long as they like.
    assert (await gone.get(f"/rooms/{private['id']}")).status_code == 200


async def test_simultaneous_quick_plays_share_a_room(crowd: list[Player]) -> None:
    rooms = await asyncio.gather(*(quick_play(player) for player in crowd for _ in range(2)))

    assert len({room["id"] for room in rooms}) == 1
    state = (await crowd[0].get(f"/rooms/{rooms[0]['id']}")).json()
    assert sorted(p["id"] for p in state["players"]) == sorted(p.id for p in crowd)


async def test_two_clocks_start_one_game(crowd: list[Player], committed_sessions: Sessions) -> None:
    for player in crowd:
        await quick_play(player)
    await finish_waiting(committed_sessions)

    await asyncio.gather(*(tick(committed_sessions) for _ in range(4)))

    async with committed_sessions() as db:
        assert await db.scalar(select(func.count()).select_from(Game)) == 1
