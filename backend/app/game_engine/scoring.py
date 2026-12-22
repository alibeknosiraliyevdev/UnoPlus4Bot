"""Points and final standings."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.game_engine.cards import Card, Value

_ACTION_POINTS = {
    Value.SKIP: 20,
    Value.REVERSE: 20,
    Value.DRAW_TWO: 20,
    Value.WILD: 50,
    Value.WILD_DRAW_FOUR: 50,
}


@dataclass(frozen=True, slots=True)
class PlayerResult:
    player: int
    placement: int
    score: int


def card_points(card: Card) -> int:
    return _ACTION_POINTS[card.value] if card.value in _ACTION_POINTS else int(card.value)


def hand_points(hand: Iterable[Card]) -> int:
    return sum(card_points(card) for card in hand)


# The winner scores the cards of the others; second place half of that, third place a quarter.
SCORING_PLACES = 3


def place_score(winner_score: int, place: int) -> int:
    """Rounded down."""
    return winner_score >> (place - 1)


def standings(
    finished: Sequence[int], scores: Sequence[int], left: Sequence[int] = ()
) -> list[PlayerResult]:
    """Rank the players in the order they got rid of their cards.

    `scores` holds what the first ones won, in the same order; everyone after them gets 0. Those
    who left the game (listed in the order they left) come last: the first to leave gets the last
    place.
    """
    order = [*finished, *reversed(left)]
    return [
        PlayerResult(player, place, scores[place - 1] if place <= len(scores) else 0)
        for place, player in enumerate(order, start=1)
    ]
