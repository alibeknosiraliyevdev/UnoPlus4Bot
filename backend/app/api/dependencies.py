"""What routes need: settings, a database transaction and the signed-in user."""

from collections.abc import AsyncIterator
from typing import Annotated, cast

from aiogram import Bot
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ApiSettings
from app.database import Sessions
from app.models import User
from app.services.auth import AuthError, read_session_token

_bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> ApiSettings:
    return cast(ApiSettings, request.app.state.settings)


def get_bot(request: Request) -> Bot:
    return cast(Bot, request.app.state.bot)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    sessions = cast(Sessions, request.app.state.sessions)
    async with sessions.begin() as db:
        yield db


AppSettings = Annotated[ApiSettings, Depends(get_settings)]
TelegramBot = Annotated[Bot, Depends(get_bot)]
# "function" commits before the response is sent, so a client is never told about unsaved changes.
Db = Annotated[AsyncSession, Depends(get_db, scope="function")]


async def get_current_user(
    db: Db,
    settings: AppSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise AuthError
    user_id = read_session_token(credentials.credentials, settings.jwt_secret.get_secret_value())
    user = await db.get(User, user_id)
    if user is None:
        raise AuthError
    return user


CurrentUser = Annotated[User, Depends(get_current_user, scope="function")]
