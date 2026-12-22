from app.bot import texts
from app.models import GameResult, User


def test_game_over_shows_everyone_who_scored() -> None:
    standings = [
        (User(first_name=name), GameResult(placement=place, score=score))
        for name, place, score in [("Ali", 1, 60), ("Vali", 2, 25), ("Sobir", 3, 0)]
    ]

    text = texts.game_finished(standings, can_replay=True)

    assert text.splitlines() == [
        "O'yin tugadi! G'olib: Ali (+60 ochko)",
        "",
        "1. Ali (+60 ochko)",
        "2. Vali (+25 ochko)",
        "3. Sobir",
    ]
