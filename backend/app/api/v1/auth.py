from fastapi import APIRouter

from app.api.dependencies import AppSettings, Db
from app.repositories.users import save_user
from app.schemas.users import LoginResult, Me, TelegramLogin
from app.services.activity import note_activity
from app.services.auth import create_session_token, verify_init_data

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/telegram")
async def sign_in(body: TelegramLogin, db: Db, settings: AppSettings) -> LoginResult:
    """Exchange the data Telegram gives the Mini App for a session token."""
    sender = verify_init_data(body.init_data, settings.bot_token.get_secret_value())
    user = await save_user(
        db,
        telegram_id=sender.id,
        first_name=sender.first_name,
        last_name=sender.last_name,
        username=sender.username,
        photo_url=sender.photo_url,
        opened_app=True,
    )
    await note_activity(db, user.id)
    token = create_session_token(user.id, settings.jwt_secret.get_secret_value())
    return LoginResult(
        access_token=token,
        user=Me.of(user),
        voice_chat=settings.voice_server is not None,
        is_admin=user.telegram_id == settings.admin_id,
    )
