from app.bot import texts
from app.models import GameResult, User
from app.services.audience import Audience, Group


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


def test_a_long_list_of_people_takes_several_messages() -> None:
    people = [User(first_name="A" * 60, telegram_id=n, username=f"user{n}") for n in range(100)]
    nobody = Group(0, [])

    messages = texts.audience(Audience(started=Group(130, people), only_app=nobody, others=nobody))

    assert len(messages) == 3
    assert all(len(text) <= texts.MAX_MESSAGE_LENGTH for text in messages)
    lines = "\n".join(messages).splitlines()
    assert lines[0] == "Botda Start bosganlar: 130"
    assert sum("ID" in line for line in lines) == 100
    assert "… va yana 30 kishi" in lines
    assert "Faqat Mini App'ga kirganlar: 0" in lines
    assert not any(line.startswith("Boshqalar") for line in lines)
