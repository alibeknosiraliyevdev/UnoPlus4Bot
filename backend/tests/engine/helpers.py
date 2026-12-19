"""Build exact game situations from short card names."""

from random import Random

from app.game_engine import Card, Color, ErrorCode, EventType, UnoGame, Value
from app.game_engine.deck import DECK

A, B, C = 1, 2, 3

_COLORS = {"r": Color.RED, "b": Color.BLUE, "g": Color.GREEN, "y": Color.YELLOW}
_ACTIONS = {"s": Value.SKIP, "r": Value.REVERSE, "d": Value.DRAW_TWO}


def face(name: str) -> tuple[Value, Color | None]:
    """`r5` red five, `bs` blue skip, `gr` green reverse, `yd` yellow draw two, `w`, `w4`."""
    if name == "w":
        return Value.WILD, None
    if name == "w4":
        return Value.WILD_DRAW_FOUR, None
    symbol = name[1:]
    return _ACTIONS[symbol] if symbol in _ACTIONS else Value(symbol), _COLORS[name[0]]


def take(pool: list[Card], names: str) -> list[Card]:
    cards = []
    for name in names.split():
        card = next(card for card in pool if (card.value, card.color) == face(name))
        pool.remove(card)
        cards.append(card)
    return cards


def make_game(*hands: str, top: str = "r5", draws: str = "") -> UnoGame:
    """A game where player 1 is to move. `draws` lists the next cards of the draw pile."""
    pool = list(DECK)
    top_cards = take(pool, top)
    dealt = {number: take(pool, names) for number, names in enumerate(hands, start=1)}
    next_cards = take(pool, draws)
    return UnoGame(
        players=list(dealt),
        hands=dealt,
        draw_pile=[*pool, *reversed(next_cards)],
        discard_pile=top_cards,
        color=top_cards[-1].color,
        seat=0,
        rng=Random(1),
    )


def card_id(game: UnoGame, player: int, name: str) -> int:
    return next(c.id for c in game.hands[player] if (c.value, c.color) == face(name))


def play(game: UnoGame, player: int, name: str, color: Color | None = None) -> list[EventType]:
    return [event.type for event in game.play(player, card_id(game, player, name), color)]


def counts(game: UnoGame) -> list[int]:
    return [len(game.hands[player]) for player in game.players]


__all__ = [
    "DECK", "A", "B", "C", "Color", "ErrorCode", "card_id", "counts", "make_game", "play", "take",
]  # fmt: skip
