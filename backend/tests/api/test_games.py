import asyncio
from datetime import UTC, datetime, timedelta
from random import Random
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select, update

from api.helpers import Player, error, sign_in, start_game
from app.database import Sessions
from app.models import Game, GameHistory, GameResult, GameStatus


def by_turn(game: dict[str, Any], players: list[Player]) -> tuple[Player, Player]:
    """The player to move and someone else."""
    current = next(p for p in players if p.id == game["current_player_id"])
    return current, next(p for p in players if p is not current)


async def expire(sessions: Sessions) -> None:
    async with sessions.begin() as db:
        past = datetime.now(UTC) - timedelta(seconds=1)
        await db.execute(update(Game).values(decision_deadline=past))


async def settle_first_card(game: dict[str, Any], players: list[Player]) -> dict[str, Any]:
    """Choose a color if the game happened to start with a wild card."""
    if game["phase"] == "choose_color":
        current, _ = by_turn(game, players)
        game = (await current.act(game["id"], "choose-color", color="red")).json()
    return game


def first_draw(game: dict[str, Any]) -> int:
    """How many cards the first player draws: two if the game opened with Draw Two."""
    return game["pending_draw"] or 1


async def test_start_deals_seven_cards(players: list[Player]) -> None:
    game = await start_game(*players)

    assert len(game["hand"]) in (7, 9)  # nine if the first card was Draw Two
    assert [p["id"] for p in game["players"]] == [p.id for p in players]
    assert 28 < game["seconds_left"] <= 30


async def test_each_player_sees_only_their_own_cards(players: list[Player]) -> None:
    game = await start_game(*players)
    states = [(await p.get(f"/games/{game['id']}")).json() for p in players]

    hands = [{card["id"] for card in state["hand"]} for state in states]
    assert not hands[0] & hands[1]
    assert not hands[1] & hands[2]
    expected = {"id", "name", "photo_url", "card_count", "place"}
    assert all(set(player) == expected for state in states for player in state["players"])
    assert not {"draw_pile", "hands", "was_bluff", "snapshot"} & set(states[0])


async def test_outsiders_cannot_see_or_play(players: list[Player]) -> None:
    game = await start_game(*players[:2])

    assert error(await players[2].get(f"/games/{game['id']}")) == (404, "game_not_found")
    assert error(await players[2].act(game["id"], "draw")) == (404, "game_not_found")
    assert error(await players[0].get(f"/games/{uuid4()}")) == (404, "game_not_found")


async def test_rule_errors(players: list[Player]) -> None:
    game = await settle_first_card(await start_game(*players), players)
    current, other = by_turn(game, players)

    assert error(await other.act(game["id"], "draw")) == (409, "not_your_turn")
    assert error(await current.act(game["id"], "pass")) == (409, "wrong_phase")
    assert error(await current.act(game["id"], "play", card_id=-1)) == (409, "card_not_in_hand")
    assert error(await current.act(game["id"], "uno")) == (409, "cannot_call_uno")
    assert error(await current.act(game["id"], "catch")) == (409, "nobody_to_catch")
    assert error(await current.post(f"/games/{game['id']}/draw")) == (422, "invalid_request")
    bad_color = await current.act(game["id"], "choose-color", color="pink")
    assert error(bad_color) == (422, "invalid_request")


async def test_repeated_request_is_applied_once(players: list[Player]) -> None:
    game = await settle_first_card(await start_game(*players), players)
    current, _ = by_turn(game, players)
    game = (await current.get(f"/games/{game['id']}")).json()
    action = str(uuid4())

    states = [
        (await current.post(f"/games/{game['id']}/draw", action_id=action)).json() for _ in range(2)
    ]

    assert len(states[0]["hand"]) == len(game["hand"]) + first_draw(game)
    assert [card["id"] for card in states[1]["hand"]] == [card["id"] for card in states[0]["hand"]]
    assert states[1]["decision"] == states[0]["decision"]


async def test_simultaneous_requests_are_applied_once(
    concurrent_http: AsyncClient, committed_sessions: Sessions
) -> None:
    people = [await sign_in(concurrent_http, number) for number in (1, 2)]
    game = await settle_first_card(await start_game(*people), people)
    current, _ = by_turn(game, people)
    game = (await current.get(f"/games/{game['id']}")).json()
    action = str(uuid4())

    same = await asyncio.gather(
        *(current.post(f"/games/{game['id']}/draw", action_id=action) for _ in range(5))
    )

    assert {response.status_code for response in same} == {200}
    assert {len(response.json()["hand"]) for response in same} == {
        len(game["hand"]) + first_draw(game)
    }
    async with committed_sessions() as db:
        draws = select(func.count()).where(GameHistory.event_type == "draw")
        assert await db.scalar(draws) == 1


async def test_simultaneous_starts_create_one_game(
    concurrent_http: AsyncClient, committed_sessions: Sessions
) -> None:
    owner, guest = [await sign_in(concurrent_http, number) for number in (1, 2)]
    room = (await owner.post("/rooms")).json()
    await guest.post(f"/rooms/{room['id']}/join", code=room["code"])

    responses = await asyncio.gather(*(owner.post(f"/rooms/{room['id']}/start") for _ in range(4)))

    assert sorted(r.status_code for r in responses) == [200, 409, 409, 409]
    async with committed_sessions() as db:
        assert await db.scalar(select(func.count()).select_from(Game)) == 1


async def test_expired_turn_passes_when_anyone_looks(
    players: list[Player], sessions: Sessions
) -> None:
    game = await settle_first_card(await start_game(*players), players)
    current, other = by_turn(game, players)
    before = next(p["card_count"] for p in game["players"] if p["id"] == current.id)
    await expire(sessions)

    state = (await other.get(f"/games/{game['id']}")).json()

    assert state["current_player_id"] != current.id
    assert state["seconds_left"] > 28
    counts = {p["id"]: p["card_count"] for p in state["players"]}
    assert counts[current.id] == before + first_draw(game)
    assert error(await current.act(game["id"], "draw")) == (409, "not_your_turn")


async def keep_two_cards(sessions: Sessions, game_id: str, player: int) -> None:
    """Put all but two of the player's cards back into the draw pile."""
    async with sessions.begin() as db:
        game = await db.get_one(Game, UUID(game_id))
        snapshot = dict(game.snapshot)
        seat = snapshot["players"].index(player)
        hands = [list(hand) for hand in snapshot["hands"]]
        snapshot["draw_pile"] = snapshot["draw_pile"] + hands[seat][2:]
        hands[seat] = hands[seat][:2]
        game.snapshot = snapshot | {"hands": hands}


async def go_out(sessions: Sessions, game_id: str, player: int) -> None:
    """Make a player the first to get rid of all cards. It must not be their turn."""
    async with sessions.begin() as db:
        game = await db.get_one(Game, UUID(game_id))
        snapshot = dict(game.snapshot)
        seat = snapshot["players"].index(player)
        assert snapshot["seat"] != seat
        hands = [list(hand) for hand in snapshot["hands"]]
        draw_pile = snapshot["draw_pile"] + hands[seat]
        hands[seat] = []
        game.snapshot = snapshot | {
            "hands": hands,
            "draw_pile": draw_pile,
            "finished": [player],
            "scores": [40],
        }


async def test_winner_watches_and_keeps_the_win_after_leaving(
    players: list[Player], sessions: Sessions
) -> None:
    game = await settle_first_card(await start_game(*players), players)
    current, winner = by_turn(game, players)
    last = next(p for p in players if p not in (current, winner))
    path, room = f"/games/{game['id']}", f"/rooms/{game['room_id']}"
    await go_out(sessions, game["id"], winner.id)

    state = (await winner.get(path)).json()
    assert (state["results"], state["hand"]) == (None, [])
    assert {p["id"]: p["place"] for p in state["players"]} == {
        winner.id: 1,
        current.id: None,
        last.id: None,
    }
    assert error(await winner.act(game["id"], "draw")) == (409, "not_your_turn")

    await winner.post(f"{room}/leave")
    assert (await last.get(path)).json()["results"] is None
    await current.post(f"{room}/leave")

    results = (await last.get(path)).json()["results"]
    assert [(r["user_id"], r["placement"], r["score"]) for r in results] == [
        (winner.id, 1, 40),
        (last.id, 2, 0),
        (current.id, 3, 0),
    ]
    # The names of players who left are still known.
    assert all(r["name"] for r in results)
    stats = (await winner.get("/users/me/stats")).json()
    assert (stats["wins"], stats["losses"]) == (1, 0)


async def test_everyone_sees_an_uno_call(players: list[Player], sessions: Sessions) -> None:
    game = await settle_first_card(await start_game(*players), players)
    current, other = by_turn(game, players)
    assert game["last_uno_call"] is None
    await keep_two_cards(sessions, game["id"], current.id)

    called = (await current.act(game["id"], "uno")).json()["last_uno_call"]
    seen = (await other.get(f"/games/{game['id']}")).json()["last_uno_call"]

    assert called == seen == {"sequence": called["sequence"], "user_id": current.id}


async def test_acting_too_late_fails(players: list[Player], sessions: Sessions) -> None:
    game = await settle_first_card(await start_game(*players), players)
    current, _ = by_turn(game, players)
    await expire(sessions)

    assert error(await current.act(game["id"], "draw")) == (409, "not_your_turn")


async def take_turn(player: Player, rng: Random, game_id: str) -> dict[str, Any]:
    state = (await player.get(f"/games/{game_id}")).json()
    if len(state["hand"]) == 2 and state["phase"] == "play" and state["playable_card_ids"]:
        await player.act(game_id, "uno")
    match state["phase"]:
        case "choose_color":
            response = await player.act(game_id, "choose-color", color="blue")
        case _ if state["playable_card_ids"]:
            response = await player.act(
                game_id, "play", card_id=rng.choice(state["playable_card_ids"])
            )
        case "after_draw":
            response = await player.act(game_id, "pass")
        case _:
            response = await player.act(game_id, "draw")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


@pytest.mark.parametrize("count", [2, 4])
async def test_whole_game(http: AsyncClient, sessions: Sessions, count: int) -> None:
    people = {p.id: p for p in [await sign_in(http, number) for number in range(1, count + 1)]}
    game = await start_game(*people.values())
    rng = Random(count)
    for _ in range(2000):
        if game["results"]:
            break
        game = await take_turn(people[game["current_player_id"]], rng, game["id"])

    results = game["results"]
    assert game["phase"] == "finished"
    assert game["seconds_left"] is None
    winner = people[results[0]["user_id"]]
    assert error(await winner.act(game["id"], "draw")) == (409, "game_finished")

    stats = (await winner.get("/users/me/stats")).json()
    assert (stats["games_played"], stats["wins"], stats["win_rate"]) == (1, 1, 1)
    assert stats["total_score"] == results[0]["score"] > 0
    [row] = (await winner.get("/users/me/history")).json()
    assert (row["game_id"], row["placement"], row["player_count"]) == (game["id"], 1, count)
    board = (await winner.get("/leaderboard")).json()
    assert (len(board), board[0]["place"], board[0]["user"]["id"]) == (count, 1, winner.id)

    async with sessions() as db:
        assert await db.scalar(select(Game.status)) is GameStatus.FINISHED
        assert await db.scalar(select(func.count()).select_from(GameResult)) == count
        sequences = (await db.scalars(select(GameHistory.sequence).order_by("sequence"))).all()
        assert list(sequences) == list(range(len(sequences)))

    owner = next(iter(people.values()))
    # Friends can play again in the same room.
    again = (await owner.post(f"/rooms/{game['room_id']}/start")).json()
    assert again["id"] != game["id"]
    assert (again["room_id"], again["results"]) == (game["room_id"], None)


async def test_history_pages(players: list[Player]) -> None:
    owner, guest, _ = players
    games = []
    for _ in range(3):
        game = await start_game(owner, guest)
        games.append(game["id"])
        await guest.post(f"/rooms/{game['room_id']}/leave")

    page = (await owner.get("/users/me/history?limit=2")).json()
    rest = (await owner.get("/users/me/history?limit=2&offset=2")).json()

    assert [row["game_id"] for row in [*page, *rest]] == games[::-1]
    assert error(await owner.get("/users/me/history?limit=0")) == (422, "invalid_request")
