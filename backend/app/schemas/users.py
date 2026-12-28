from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, Field

from app.models import User, UserStatistics
from app.services.audience import AudienceGroup


class TelegramLogin(BaseModel):
    init_data: str = Field(max_length=8192, description="`Telegram.WebApp.initData`, unchanged")


class PublicUser(BaseModel):
    """What other players see."""

    id: int
    name: str
    photo_url: str | None

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(id=user.id, name=user.first_name, photo_url=user.photo_url)


class Me(PublicUser):
    username: str | None

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(
            id=user.id, name=user.first_name, photo_url=user.photo_url, username=user.username
        )


class Person(Me):
    """What the admin sees."""

    telegram_id: int

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(
            id=user.id,
            name=user.full_name,
            photo_url=user.photo_url,
            username=user.username,
            telegram_id=user.telegram_id,
        )


class People(BaseModel):
    counts: dict[AudienceGroup, int] = Field(description="How many people are in each group")
    users: list[Person]


class LoginResult(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Me
    voice_chat: bool = Field(description="Whether friends can talk to each other in their rooms")
    is_admin: bool


class Statistics(BaseModel):
    games_played: int
    wins: int
    losses: int
    win_rate: float = Field(description="From 0 to 1")
    total_score: int

    @classmethod
    def of(cls, stats: UserStatistics) -> Self:
        played = stats.games_played
        return cls(
            games_played=played,
            wins=stats.wins,
            losses=played - stats.wins,
            win_rate=stats.wins / played if played else 0,
            total_score=stats.total_score,
        )


class LeaderboardRow(BaseModel):
    place: int
    user: PublicUser
    statistics: Statistics


class HistoryRow(BaseModel):
    game_id: UUID
    finished_at: datetime
    placement: int
    score: int
    player_count: int
