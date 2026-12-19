from collections import Counter

import pytest

from app.game_engine import Color, Value
from app.game_engine.scoring import PlayerResult, card_points, standings
from engine.helpers import DECK, take


def test_deck_has_the_classic_108_cards() -> None:
    faces = Counter((card.value, card.color) for card in DECK)
    numbers = [value for value in Value if value.value.isdigit()]

    assert len(DECK) == 108
    for color in Color:
        assert faces[Value.ZERO, color] == 1
        assert all(faces[value, color] == 2 for value in numbers if value is not Value.ZERO)
        assert all(
            faces[value, color] == 2 for value in (Value.SKIP, Value.REVERSE, Value.DRAW_TWO)
        )
    assert faces[Value.WILD, None] == faces[Value.WILD_DRAW_FOUR, None] == 4
    assert sum(faces[value, color] for value in numbers for color in Color) == 76


def test_card_id_is_its_position_in_the_deck() -> None:
    assert [card.id for card in DECK] == list(range(108))


@pytest.mark.parametrize(
    ("name", "points"),
    [("r0", 0), ("r9", 9), ("rs", 20), ("rr", 20), ("rd", 20), ("w", 50), ("w4", 50)],
)
def test_card_points(name: str, points: int) -> None:
    assert card_points(take(list(DECK), name)[0]) == points


def test_winner_scores_all_remaining_points_and_equal_losers_share_a_place() -> None:
    pool = list(DECK)
    hands = {1: take(pool, "w"), 2: [], 3: take(pool, "r5"), 4: take(pool, "b3 b2")}

    assert standings(hands, winner=2) == [
        PlayerResult(2, 1, 60, 0),
        PlayerResult(3, 2, 0, 5),
        PlayerResult(4, 2, 0, 5),
        PlayerResult(1, 4, 0, 50),
    ]
