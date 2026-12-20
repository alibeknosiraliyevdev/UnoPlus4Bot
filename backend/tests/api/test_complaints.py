from conftest import FakeTelegram

from api.helpers import Player, error
from app.services.complaints import HOURLY_LIMIT, MAX_COMPLAINT_LENGTH


async def test_complaint_reaches_the_admin(players: list[Player], telegram: FakeTelegram) -> None:
    response = await players[0].post("/complaints", text="  Vali aldayapti ")

    assert response.status_code == 204
    [sent] = telegram.sent
    assert sent.chat_id == 99
    assert sent.text.endswith("Kimdan: User1 (ID 1)\n\nVali aldayapti")


async def test_player_is_not_told_about_delivery_problems(
    players: list[Player], telegram: FakeTelegram
) -> None:
    telegram.blocked_by.add(99)

    assert (await players[0].post("/complaints", text="salom")).status_code == 204


async def test_limits(players: list[Player], telegram: FakeTelegram) -> None:
    for text in ("", "   ", "a" * (MAX_COMPLAINT_LENGTH + 1)):
        assert error(await players[0].post("/complaints", text=text)) == (422, "invalid_request")
    for _ in range(HOURLY_LIMIT):
        await players[0].post("/complaints", text="salom")

    response = await players[0].post("/complaints", text="salom")

    assert error(response) == (429, "too_many_complaints")
    assert len(telegram.sent) == HOURLY_LIMIT
