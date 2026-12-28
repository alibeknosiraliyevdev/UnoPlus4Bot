"""Users, their totals and achievements."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    first_name: Mapped[str] = mapped_column(Text)
    last_name: Mapped[str | None] = mapped_column(Text)
    username: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(Text)
    # When the bot sent the rules, which it does on the first /start.
    rules_sent_at: Mapped[datetime | None]
    # Has written to the bot in private, which takes pressing Start. None: came before this was
    # recorded and has not written since.
    started_bot: Mapped[bool | None]
    opened_app: Mapped[bool] = mapped_column(server_default=false())

    @property
    def full_name(self) -> str:
        return " ".join(filter(None, [self.first_name, self.last_name]))


class UserStatistics(TimestampMixin, Base):
    """Totals for the leaderboard. Losses and win rate are derived from them."""

    __tablename__ = "user_statistics"
    __table_args__ = (
        CheckConstraint("wins >= 0 AND wins <= games_played", name="wins_range"),
        CheckConstraint("total_score >= 0", name="total_score_not_negative"),
        Index("ix_user_statistics_ranking", "wins", "total_score"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    games_played: Mapped[int] = mapped_column(server_default="0")
    wins: Mapped[int] = mapped_column(server_default="0")
    total_score: Mapped[int] = mapped_column(server_default="0")


class UserActivity(Base):
    """The user did something in the bot or the Mini App on that day, in Uzbek time."""

    __tablename__ = "user_activity"
    __table_args__ = (Index("ix_user_activity_day", "day"),)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(primary_key=True)


class UserAchievement(Base):
    __tablename__ = "user_achievements"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    earned_at: Mapped[CreatedAt]
