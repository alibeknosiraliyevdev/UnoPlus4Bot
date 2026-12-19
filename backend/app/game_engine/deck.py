"""The classic 108-card deck."""

from app.game_engine.cards import WILD_VALUES, Card, Color, Value


def _build_deck() -> tuple[Card, ...]:
    faces: list[tuple[Value, Color | None]] = []
    for color in Color:
        for value in Value:
            if value not in WILD_VALUES:
                copies = 1 if value is Value.ZERO else 2
                faces += [(value, color)] * copies
    faces += [(Value.WILD, None), (Value.WILD_DRAW_FOUR, None)] * 4
    return tuple(Card(number, value, color) for number, (value, color) in enumerate(faces))


# In order of ID, so DECK[card_id] is that card. Saved games depend on this order.
DECK = _build_deck()
