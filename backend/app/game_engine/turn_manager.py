"""Turn order."""


def seat_after(seat: int, direction: int, players: int, steps: int = 1) -> int:
    """The seat reached by moving a number of steps in the direction of play (1 or -1)."""
    return (seat + direction * steps) % players
