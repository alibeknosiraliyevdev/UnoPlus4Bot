"""One format for every error: `{"error": {"code": ..., "details": ...}}`."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.game_engine import GameRuleError
from app.services.auth import AuthError
from app.services.chat import TooManyMessagesError
from app.services.complaints import TooManyComplaintsError
from app.services.errors import RoomError, RoomErrorCode

_ROOM_STATUS = {
    RoomErrorCode.NOT_FOUND: 404,
    RoomErrorCode.GAME_NOT_FOUND: 404,
    RoomErrorCode.NOT_OWNER: 403,
    RoomErrorCode.REMOVED: 403,
    RoomErrorCode.PLAYER_NOT_FOUND: 404,
    RoomErrorCode.NOT_GROUP_MEMBER: 403,
}


def room_error_status(error: RoomError) -> int:
    return _ROOM_STATUS.get(error.code, 409)


def _response(status: int, code: str, details: Any = None, headers: Any = None) -> JSONResponse:
    error = {"code": code} if details is None else {"code": code, "details": details}
    return JSONResponse({"error": error}, status_code=status, headers=headers)


async def _auth_error(_: Request, error: Exception) -> JSONResponse:
    return _response(401, "unauthorized", headers={"WWW-Authenticate": "Bearer"})


async def _room_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RoomError)
    return _response(room_error_status(error), error.code.value)


async def _rule_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, GameRuleError)
    return _response(409, error.code.value)


async def _too_many_complaints(_: Request, error: Exception) -> JSONResponse:
    return _response(429, "too_many_complaints")


async def _too_many_messages(_: Request, error: Exception) -> JSONResponse:
    return _response(429, "too_many_messages")


async def _invalid_request(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    # Without the input itself, which may be a secret.
    details = [{"field": list(e["loc"]), "message": e["msg"]} for e in error.errors()]
    return _response(422, "invalid_request", details)


async def _http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)
    code = str(error.detail).lower().replace(" ", "_")
    return _response(error.status_code, code, headers=error.headers)


async def _unexpected_error(_: Request, error: Exception) -> JSONResponse:
    # The server logs the traceback.
    return _response(500, "internal_error")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AuthError, _auth_error)
    app.add_exception_handler(RoomError, _room_error)
    app.add_exception_handler(GameRuleError, _rule_error)
    app.add_exception_handler(TooManyComplaintsError, _too_many_complaints)
    app.add_exception_handler(TooManyMessagesError, _too_many_messages)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
