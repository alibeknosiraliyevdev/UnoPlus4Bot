from fastapi import APIRouter, BackgroundTasks

from app.api.dependencies import AppSettings, CurrentUser, Db, TelegramBot
from app.bot.services.notifications import notify_admin
from app.schemas.complaints import NewComplaint
from app.services.complaints import save_complaint

router = APIRouter(prefix="/complaints", tags=["complaints"])


@router.post("", status_code=204)
async def complain(
    body: NewComplaint,
    user: CurrentUser,
    db: Db,
    bot: TelegramBot,
    settings: AppSettings,
    background: BackgroundTasks,
) -> None:
    """Send a complaint to the admin. At most five an hour."""
    complaint = await save_complaint(db, user.id, body.text)
    # After the response, so that the player does not wait for Telegram.
    background.add_task(notify_admin, bot, settings.admin_id, complaint, user)
