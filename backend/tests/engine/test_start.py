from random import Random

import pytest

from app.game_engine import Color, EventType, Phase, UnoGame, Value
from engine.helpers import DECK, take


def deal(first: str, players: int, dealer: int = 0) -> tuple[UnoGame, list[EventType]]:
    """Deal so that the given card is turned up first."""
    pool = [card for card in DECK if card.value is not Value.WILD_DRAW_FOUR]
    top = take(pool, first)
    hands = 7 * players
    deck = [*pool[hands:], *top, *pool[:hands]]
    deck = [*[card for card in DECK if card not in deck], *deck]
    game, events = UnoGame.deal(range(1, players + 1), deck, dealer, Random(1))
    assert game.top_card == top[0]
    return game, [event.type for event in events]


@pytest.mark.parametrize("players", [2, 10])
def test_everyone_gets_seven_cards(players: int) -> None:
    game, _ = deal("r5", players)

    assert [len(hand) for hand in game.hands.values()] == [7] * players
    assert len(game.draw_pile) == 108 - 7 * players - 1


@pytest.mark.parametrize("players", [[], [1], list(range(11)), [1, 1]])
def test_rejects_wrong_players(players: list[int]) -> None:
    with pytest.raises(ValueError, match="player"):
        UnoGame.start(players)


def test_number_card_starts_after_the_dealer() -> None:
    game, events = deal("r5", players=3, dealer=2)

    assert (game.current_player, game.color, game.phase) == (1, Color.RED, Phase.PLAY)
    assert events == [EventType.STARTED]


@pytest.mark.parametrize(("players", "current"), [(3, 3), (2, 1)])
def test_first_skip_skips_the_first_player(players: int, current: int) -> None:
    assert deal("rs", players)[0].current_player == current


def test_first_reverse_lets_the_dealer_start_the_other_way() -> None:
    game, _ = deal("rr", players=3)
    assert (game.current_player, game.direction) == (1, -1)

    game.timeout()
    assert game.current_player == 3


def test_first_reverse_with_two_players_lets_the_dealer_start() -> None:
    assert deal("rr", players=2)[0].current_player == 1


def test_first_draw_two_hits_the_first_player() -> None:
    game, _ = deal("rd", players=3)
    assert (game.current_player, game.pending_draw) == (2, 2)

    game.draw(2)

    assert len(game.hands[2]) == 9
    assert game.current_player == 3


def test_first_wild_lets_the_first_player_choose_a_color_and_play() -> None:
    game, _ = deal("w", players=3)
    assert (game.current_player, game.phase, game.color) == (2, Phase.CHOOSE_COLOR, None)

    game.choose_color(2, Color.GREEN)

    assert (game.current_player, game.phase, game.color) == (2, Phase.PLAY, Color.GREEN)


def test_wild_draw_four_never_starts_a_game() -> None:
    pool = list(DECK)
    fours = take(pool, "w4 w4 w4 w4")
    game, _ = UnoGame.deal([1, 2], [*pool[14:], *fours, *pool[:14]], 0, Random(1))

    assert game.top_card.value is not Value.WILD_DRAW_FOUR
    assert len(game.draw_pile) == 93


def test_shuffle_depends_only_on_the_random_source() -> None:
    first, second, other = (UnoGame.start([1, 2, 3], Random(seed))[0] for seed in (1, 1, 2))

    assert first == second
    assert first != other
