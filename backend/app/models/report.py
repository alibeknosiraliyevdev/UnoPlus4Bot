"""What the bot reported to the admin."""

from datetime import date

from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt


class DailyReport(Base):
    """The morning report of that day, in Uzbek time, went out. Keeps it to one a day."""

    __tablename__ = "daily_reports"

    day: Mapped[date] = mapped_column(primary_key=True)
    sent_at: Mapped[CreatedAt]


class DailyBackup(Base):
    """The backup of that day, in Uzbek time, went out."""

    __tablename__ = "daily_backups"

    day: Mapped[date] = mapped_column(primary_key=True)
    sent_at: Mapped[CreatedAt]
