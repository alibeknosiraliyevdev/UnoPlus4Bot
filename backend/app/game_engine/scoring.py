"""Points and final standings."""

from collections.abc import Iterable, Mapping, Sequence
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
    hand_points: int


def card_points(card: Card) -> int:
    return _ACTION_POINTS[card.value] if card.value in _ACTION_POINTS else int(card.value)


def hand_points(hand: Iterable[Card]) -> int:
    return sum(card_points(card) for card in hand)


def standings(
    hands: Mapping[int, Sequence[Card]], winner: int, left: Sequence[int] = ()
) -> list[PlayerResult]:
    """Rank the players. The winner scores the points left in all other hands.

    The others are ranked by fewest points left, and share a place when equal. Those who left the
    game (listed in the order they left) come last: the first to leave gets the last place.
    """
    points = {player: hand_points(hand) for player, hand in hands.items()}
    losers = {player: total for player, total in points.items() if player != winner}
    results = [PlayerResult(winner, 1, sum(losers.values()), points[winner])]
    for player, total in sorted(losers.items(), key=lambda item: item[1]):
        place = 2 + sum(other < total for other in losers.values())
        results.append(PlayerResult(player, place, 0, total))
    last = len(hands) + len(left)
    results += [PlayerResult(player, last - n, 0, 0) for n, player in enumerate(left)][::-1]
    return results
