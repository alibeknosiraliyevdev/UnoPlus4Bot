from pathlib import Path
from uuid import uuid4

import pytest
from conftest import FAKE_TOKEN
from fastapi.testclient import TestClient
from httpx2 import AsyncClient
from pydantic import ValidationError
from sqlalchemy import event
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from api.helpers import Player, error
from app.main import create_app


def test_starts_with_settings_from_the_environment(env_file: Path) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD=x\nJWT_SECRET={'s' * 32}\n")

    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert (response.status_code, response.json()) == (200, {"status": "ok", "runs_bot": False})


def test_refuses_a_short_secret(env_file: Path) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD=x\nJWT_SECRET=short\n")

    with pytest.raises(ValidationError, match="jwt_secret"), TestClient(create_app()):
        pass


def test_serves_the_mini_app(env_file: Path, tmp_path: Path) -> None:
    env_file.write_text(f"BOT_TOKEN={FAKE_TOKEN}\nPOSTGRES_PASSWORD=x\nJWT_SECRET={'s' * 32}\n")
    built = tmp_path / "dist"  # next to the .env
    (built / "assets").mkdir(parents=True)
    (built / "index.html").write_text("the game")
    (built / "assets" / "index-1.js").write_text("code")

    with TestClient(create_app(built)) as client:
        page, script = client.get("/"), client.get("/assets/index-1.js")
        assert (page.text, page.headers["Cache-Control"]) == ("the game", "no-cache")
        assert script.text == "code"
        assert "immutable" in script.headers["Cache-Control"]
        assert client.get("/health").json() == {"status": "ok", "runs_bot": False}
        assert client.get("/api/v1/users/me").status_code == 401
        assert client.get("/api/nothing").json() == {"error": {"code": "not_found"}}
        assert client.get("/%2e%2e/.env").status_code == 404
        with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/nothing"):
            pass
        with client.websocket_connect(f"/ws/v1/rooms/{uuid4()}") as socket:
            socket.send_json({"token": "wrong"})
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()
            assert closed.value.code == 4401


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
