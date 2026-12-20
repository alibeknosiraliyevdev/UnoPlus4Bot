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


def test_places_follow_the_order_of_going_out_and_only_the_winner_scores() -> None:
    assert standings([2, 3, 1], winner_score=60, left=[5, 4]) == [
        PlayerResult(2, 1, 60),
        PlayerResult(3, 2, 0),
        PlayerResult(1, 3, 0),
        PlayerResult(4, 4, 0),
        PlayerResult(5, 5, 0),
    ]
