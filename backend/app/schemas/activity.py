from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class Day(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    active: int = Field(description="Wrote to the bot or opened the Mini App")
    new: int = Field(description="Came for the first time")
    games: int = Field(description="Games started")


class Activity(BaseModel):
    """How many people came and played. Days are in Uzbek time."""

    model_config = ConfigDict(from_attributes=True)

    days: list[Day] = Field(description="Today first")
    active: int = Field(description="Different people active on any of the days")
    active_since: date | None = Field(description="The first day active people were counted")
    users: int
