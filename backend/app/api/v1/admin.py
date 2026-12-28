from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import AppSettings, Db, TelegramBot, require_admin
from app.bot.services.notifications import send_profile_link
from app.models import User
from app.schemas.users import People, Person
from app.services.audience import AudienceGroup, count_audience, list_audience

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/users")
async def people(
    db: Db, group: AudienceGroup = AudienceGroup.STARTED, before: int | None = None
) -> People:
    """One page of the people in a group, the last to come first."""
    users = await list_audience(db, group, before)
    return People(counts=await count_audience(db), users=[Person.of(user) for user in users])


@router.post("/users/{user_id}/link", status_code=204)
async def send_link(user_id: int, db: Db, bot: TelegramBot, settings: AppSettings) -> None:
    """Send the admin a link to someone's profile. Only the bot can make one without a username."""
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "user_not_found")
    assert settings.admin_id is not None
    if not await send_profile_link(bot, settings.admin_id, user):
        raise HTTPException(409, "link_not_sent")
