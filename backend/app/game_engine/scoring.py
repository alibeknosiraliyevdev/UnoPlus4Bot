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


def standings(
    finished: Sequence[int], winner_score: int, left: Sequence[int] = ()
) -> list[PlayerResult]:
    """Rank the players in the order they got rid of their cards. Only the winner scores.

    Those who left the game (listed in the order they left) come last: the first to leave gets the
    last place.
    """
    order = [*finished, *reversed(left)]
    return [
        PlayerResult(player, place, winner_score if place == 1 else 0)
        for place, player in enumerate(order, start=1)
    ]
