from pathlib import Path

import pytest
from conftest import FAKE_TOKEN
from fastapi.testclient import TestClient
from httpx2 import AsyncClient
from pydantic import ValidationError
from sqlalchemy import event
from sqlalchemy.orm import Session

from api.helpers import Player, error
from app.main import create_app


def test_starts_with_settings_from_the_environment(env_file: Path) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD=x\nJWT_SECRET={'s' * 32}\n")

    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_refuses_a_short_secret(env_file: Path) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD=x\nJWT_SECRET=short\n")

    with pytest.raises(ValidationError, match="jwt_secret"), TestClient(create_app()):
        pass


async def test_errors_share_one_format(http: AsyncClient, players: list[Player]) -> None:
    assert error(await http.get("/nothing")) == (404, "not_found")
    assert error(await http.get("/api/v1/auth/telegram")) == (405, "method_not_allowed")
    assert error(await players[0].get("/rooms/not-a-uuid")) == (422, "invalid_request")


async def test_validation_errors_do_not_repeat_the_input(http: AsyncClient) -> None:
    response = await http.post("/api/v1/auth/telegram", json={"init_data": "secret" * 2000})

    assert error(response) == (422, "invalid_request")
    assert "secretsecret" not in response.text


async def test_failed_commit_is_not_reported_as_success(
    http: AsyncClient, players: list[Player]
) -> None:
    def fail(session: Session) -> None:
        raise RuntimeError("secret detail")

    event.listen(Session, "before_commit", fail)
    try:
        response = await players[0].post("/rooms")
    finally:
        event.remove(Session, "before_commit", fail)

    assert error(response) == (500, "internal_error")
    assert "secret detail" not in response.text
