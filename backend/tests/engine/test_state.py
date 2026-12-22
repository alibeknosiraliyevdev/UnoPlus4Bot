import json
import subprocess
import sys
from dataclasses import asdict
from random import Random

import pytest

from app.game_engine import ErrorCode, GameRuleError, Phase, UnoGame, Value
from engine.helpers import A, B, C, Color, card_id, make_game, play


def act_randomly(game: UnoGame, rng: Random) -> None:
    """Make one legal move. Sometimes forget UNO, catch someone, run out of time or leave."""
    player = game.current_player
    if game.uno_pending is not None and rng.random() < 0.5:
        caller = rng.choice(game.active_players)
        (game.call_uno if caller == game.uno_pending else game.catch_uno)(caller)
        return
    if rng.random() < 0.05:
        game.timeout()
        return
    if rng.random() < 0.002:
        game.remove_player(rng.choice(game.players))
        return
    match game.phase:
        case Phase.CHOOSE_COLOR:
            game.choose_color(player, rng.choice(list(Color)))
        case _:
            playable = game.view_for(player).playable_card_ids
            if playable and rng.random() < 0.9:
                game.play(player, rng.choice(playable))
            elif game.phase is Phase.AFTER_DRAW:
                game.pass_turn(player)
            else:
                game.draw(player)


@pytest.mark.parametrize("players", range(2, 11))
def test_random_games_stay_consistent_and_finish(players: int) -> None:
    for seed in range(20):
        rng = Random(f"{players}-{seed}")
        game, _ = UnoGame.start(range(1, players + 1), rng)
        for _ in range(20_000):
            if game.phase is Phase.FINISHED:
                break
            decision = game.decision
            act_randomly(game, rng)
            # Loading checks that all 108 cards exist exactly once.
            saved = json.loads(json.dumps(game.to_dict()))
            assert UnoGame.from_dict(saved) == game
            assert game.decision >= decision
            # A wild card has no color until it is chosen, or if it ended the game.
            if game.phase is Phase.CHOOSE_COLOR:
                assert game.color is None
            elif game.color is None:
                assert not game.active_players and game.top_card.is_wild
            if game.active_players:
                assert len(game.active_players) >= 2
                assert all(not game.hands[p] for p in game.finished if p in game.hands)
                # Only the color of the last card is left to choose for someone without cards.
                is_active = game.current_player in game.active_players
                assert is_active or game.phase is Phase.CHOOSE_COLOR
            draw_cards = (Value.DRAW_TWO, Value.WILD_DRAW_FOUR)
            assert game.pending_draw == 0 or game.top_card.value in draw_cards
        results = game.results()  # raises if the game did not finish
        assert results[0].player == game.winner
        assert [r.placement for r in results].count(1) == 1
        assert {r.player for r in results} == set(range(1, players + 1))
        assert [r.placement for r in results] == list(range(1, players + 1))


def test_restored_game_continues() -> None:
    game = make_game("w4 r1 b2", "b3 r4")
    play(game, A, "w4", Color.BLUE)

    restored = UnoGame.from_dict(json.loads(json.dumps(game.to_dict())))
    restored.draw(B)

    assert len(restored.hands[B]) == 6


def test_game_waiting_for_a_challenge_continues_after_the_rules_changed() -> None:
    game = make_game("w4 r1 b2", "b3 r4")
    play(game, A, "w4", Color.BLUE)
    saved = game.to_dict()
    saved |= {"phase": "challenge", "was_bluff": True, "pending_draw": 0}

    restored = UnoGame.from_dict(saved)

    assert (restored.phase, restored.pending_draw, restored.current_player) == (Phase.PLAY, 4, B)


def test_game_finished_under_the_old_rules_keeps_its_standings() -> None:
    saved = make_game("w r5", "r1", "r2 r3", "").to_dict()
    del saved["finished"], saved["scores"]
    saved |= {"phase": "finished", "winner": 4}

    restored = UnoGame.from_dict(saved)

    assert [(r.player, r.score) for r in restored.results()] == [(4, 61), (2, 0), (3, 0), (1, 0)]


def test_game_saved_while_only_the_winner_scored_keeps_the_score() -> None:
    game = make_game("r1", "r3 r4", "r6 w")
    play(game, A, "r1")
    saved = game.to_dict()
    del saved["scores"]
    saved["winner_score"] = 63

    restored = UnoGame.from_dict(saved)
    play(restored, B, "r3")
    play(restored, C, "r6")
    play(restored, B, "r4")

    assert [r.score for r in restored.results()] == [63, 31, 0]


def test_damaged_save_is_rejected() -> None:
    data = make_game("r1 r2", "r3 r4").to_dict()
    data["draw_pile"][0] = data["draw_pile"][1]

    with pytest.raises(ValueError, match="every card exactly once"):
        UnoGame.from_dict(data)


def test_view_shows_only_the_players_own_cards() -> None:
    game = make_game("r1 b2", "r3 r4 g9", draws="y7")

    view = game.view_for(B)

    assert view.hand == game.hands[B]
    assert view.card_counts == {A: 2, B: 3}
    assert view.playable_card_ids == []
    shown = {card["id"] for card in [*asdict(view)["hand"], asdict(view)["top_card"]]}
    hidden = {card.id for card in [*game.hands[A], *game.draw_pile]}
    assert not shown & hidden


def test_view_lists_playable_cards_for_the_current_player() -> None:
    game = make_game("r1 b2 w", "r3 r4", draws="r9")
    assert set(game.view_for(A).playable_card_ids) == {
        card_id(game, A, "r1"),
        card_id(game, A, "w"),
    }

    game.draw(A)

    assert game.view_for(A).playable_card_ids == [card_id(game, A, "r9")]


def test_changing_a_view_does_not_change_the_game() -> None:
    game = make_game("r1 r2", "r3 r4")

    game.view_for(A).hand.clear()

    assert len(game.hands[A]) == 2


def test_strangers_have_no_view() -> None:
    with pytest.raises(GameRuleError) as caught:
        make_game("r1 r2", "r3 r4").view_for(99)

    assert caught.value.code is ErrorCode.UNKNOWN_PLAYER


def test_engine_uses_only_itself_and_the_standard_library() -> None:
    code = (
        "import sys; before = set(sys.modules); import app.game_engine;"
        "new = {name for name in sys.modules if name not in before};"
        "print(*sorted(name for name in new if name.split('.')[0] not in sys.stdlib_module_names))"
    )
    output = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.split()

    assert output
    assert all(name == "app" or name.startswith("app.game_engine") for name in output)
