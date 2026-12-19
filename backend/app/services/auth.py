"""Signing in with Telegram Mini App data."""

from datetime import UTC, datetime, timedelta

import jwt
from aiogram.utils.web_app import WebAppUser, safe_parse_webapp_init_data

# The Mini App exchanges its data for a session right after opening.
MAX_INIT_DATA_AGE = timedelta(hours=1)
CLOCK_TOLERANCE = timedelta(minutes=1)
SESSION_LIFETIME = timedelta(hours=12)
ALGORITHM = "HS256"


class AuthError(Exception):
    """The caller did not prove who they are. The reason is deliberately not given."""


def verify_init_data(init_data: str, bot_token: str) -> WebAppUser:
    """Check Telegram's signature and the age of the data, and return the user in it."""
    try:
        data = safe_parse_webapp_init_data(bot_token, init_data)
    except ValueError as error:
        raise AuthError from error
    age = datetime.now(UTC) - data.auth_date
    if data.user is None or data.user.is_bot or not -CLOCK_TOLERANCE <= age <= MAX_INIT_DATA_AGE:
        raise AuthError
    return data.user


def create_session_token(user_id: int, secret: str) -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": now, "exp": now + SESSION_LIFETIME}
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_session_token(token: str, secret: str) -> int:
    """Return the user ID."""
    try:
        claims = jwt.decode(
            token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]}
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as error:
        raise AuthError from error
