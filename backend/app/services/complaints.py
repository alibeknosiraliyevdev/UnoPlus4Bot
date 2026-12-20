"""Complaints from players to the admin."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Complaint, User
from app.repositories.rooms import lock_user

MAX_COMPLAINT_LENGTH = 1000
# Keeps one person from flooding the admin.
HOURLY_LIMIT = 5


class TooManyComplaintsError(Exception):
    """The user has to wait before sending another complaint."""


async def save_complaint(db: AsyncSession, user_id: int, text: str) -> Complaint:
    await lock_user(db, user_id)
    hour_ago = datetime.now(UTC) - timedelta(hours=1)
    recent = select(func.count()).where(
        Complaint.user_id == user_id, Complaint.created_at > hour_ago
    )
    if (await db.scalar(recent) or 0) >= HOURLY_LIMIT:
        raise TooManyComplaintsError
    complaint = Complaint(user_id=user_id, text=text)
    db.add(complaint)
    await db.flush()
    return complaint


async def get_latest_complaints(
    db: AsyncSession, limit: int = 5
) -> Sequence[tuple[Complaint, User]]:
    """The newest complaints, oldest of them first."""
    query = (
        select(Complaint, User)
        .join(User, User.id == Complaint.user_id)
        .order_by(Complaint.id.desc())
        .limit(limit)
    )
    return [(complaint, user) for complaint, user in await db.execute(query)][::-1]
