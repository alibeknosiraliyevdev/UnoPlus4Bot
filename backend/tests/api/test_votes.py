"""Voting out a player who stopped playing."""

from typing import Any

from api.helpers import Player, error, start_game
from api.test_clock import act_somehow, expire_turns
from api.test_games import settle_first_card
from app.database import Sessions


async def miss_a_turn(absent: Player, others: list[Player], sessions: Sessions) -> str:
    """Start a game in which `absent` missed a turn and is to move again. Return the game's path."""
    game = await settle_first_card(await start_game(absent, *others), [absent, *others])
    people = {p.id: p for p in [absent, *others]}
    path = f"/games/{game['id']}"
    while game["current_player_id"] != absent.id:
        game = await act_somehow(people[game["current_player_id"]], game)
    await expire_turns(sessions)
    game = (await others[0].get(path)).json()
    while game["current_player_id"] != absent.id:
        game = await act_somehow(people[game["current_player_id"]], game)
    return path


async def vote(voter: Player, path: str, target: Player) -> Any:
    return await voter.post(f"{path}/remove", user_id=target.id)


async def test_the_other_player_alone_can_vote_out(
    players: list[Player], sessions: Sessions
) -> None:
    absent, present, _ = players
    path = await miss_a_turn(absent, [present], sessions)

    state = (await present.get(path)).json()
    assert state["removal_vote"] == {"user_id": absent.id, "votes": 0, "needed": 1, "voted": False}
    assert (await vote(present, path, absent)).status_code == 204

    results = (await present.get(path)).json()["results"]
    assert [r["user_id"] for r in results] == [present.id, absent.id]
    assert error(await absent.get(path)) == (404, "game_not_found")


async def test_more_than_half_of_the_others_have_to_agree(
    players: list[Player], sessions: Sessions
) -> None:
    absent, first, second = players
    path = await miss_a_turn(absent, [first, second], sessions)

    assert (await vote(first, path, absent)).status_code == 204
    assert (await vote(first, path, absent)).status_code == 204  # counted once
    seen = (await second.get(path)).json()["removal_vote"]
    assert (seen["votes"], seen["needed"], seen["voted"]) == (1, 2, False)
    assert (await first.get(path)).json()["removal_vote"]["voted"] is True

    await vote(second, path, absent)

    state = (await first.get(path)).json()
    assert {p["id"] for p in state["players"]} == {first.id, second.id}
    assert state["results"] is None
    assert error(await absent.get(path)) == (404, "game_not_found")


async def test_acting_cancels_the_votes(players: list[Player], sessions: Sessions) -> None:
    absent, first, second = players
    path = await miss_a_turn(absent, [first, second], sessions)
    await vote(first, path, absent)

    await act_somehow(absent, (await absent.get(path)).json())

    assert (await first.get(path)).json()["removal_vote"] is None
    assert error(await vote(second, path, absent)) == (409, "player_still_playing")


async def test_only_a_player_who_missed_a_turn_can_be_voted_out(players: list[Player]) -> None:
    game = await settle_first_card(await start_game(*players), players)
    path = f"/games/{game['id']}"
    current = next(p for p in players if p.id == game["current_player_id"])
    other = next(p for p in players if p is not current)

    assert game["removal_vote"] is None
    assert error(await vote(other, path, current)) == (409, "player_still_playing")
    assert error(await vote(current, path, current)) == (409, "player_still_playing")
