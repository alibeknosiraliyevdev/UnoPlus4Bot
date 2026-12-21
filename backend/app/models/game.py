"""Games, their results and event log. A game is one round."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, text_enum


class GameStatus(StrEnum):
    ACTIVE = "active"
    FINISHED = "finished"
    ABORTED = "aborted"


class Game(Base):
    __tablename__ = "games"
    __table_args__ = (
        CheckConstraint("(status = 'active') = (finished_at IS NULL)", name="finished_at_set"),
        CheckConstraint("snapshot_version >= 0", name="snapshot_version_not_negative"),
        Index(
            "uq_games_active_room",
            "room_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    room_id: Mapped[UUID] = mapped_column(ForeignKey("game_rooms.id"), index=True)
    status: Mapped[GameStatus] = mapped_column(
        text_enum(GameStatus, "status"), server_default=GameStatus.ACTIVE.value
    )
    # The engine state. Contains every player's cards: never send to clients.
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    snapshot_version: Mapped[int] = mapped_column(server_default="0")
    started_at: Mapped[CreatedAt]
    finished_at: Mapped[datetime | None]
    # When the current decision runs out. Empty once the game is over.
    decision_deadline: Mapped[datetime | None]


class GameResult(Base):
    __tablename__ = "game_results"
    __table_args__ = (
        CheckConstraint("placement BETWEEN 1 AND 10", name="placement_range"),
        CheckConstraint("score >= 0", name="score_not_negative"),
        Index(
            "uq_game_results_winner",
            "game_id",
            unique=True,
            postgresql_where=text("placement = 1"),
        ),
    )

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    placement: Mapped[int] = mapped_column(SmallInteger)
    score: Mapped[int] = mapped_column(server_default="0")


class GameNotice(Base):
    """A game whose start or end the bot still has to tell the players about."""

    __tablename__ = "game_notices"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    game_id: Mapped[UUID] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))


class GameMessage(Base):
    """What a player wrote to the others during a game. Deleted when the game ends."""

    __tablename__ = "game_messages"
    __table_args__ = (Index("ix_game_messages_game_id_id", "game_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    game_id: Mapped[UUID] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[CreatedAt]


class RemovalVote(Base):
    """A player's vote to send away the current player, who has been missing turns.

    It counts only until that player does something. Deleted when the game ends.
    """

    __tablename__ = "removal_votes"

    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), primary_key=True
    )
    target_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    voter_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    # The `sequence` of the player's last action when the vote was cast; 0 if they had none.
    last_action: Mapped[int]
    created_at: Mapped[CreatedAt]


class GameHistory(Base):
    """Log of a game: one row for each change of its state, with the events it caused."""

    __tablename__ = "game_history"
    __table_args__ = (
        UniqueConstraint("game_id", "sequence"),
        UniqueConstraint("game_id", "user_id", "action_id"),
        CheckConstraint("sequence >= 0", name="sequence_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    game_id: Mapped[UUID] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    # Empty for events that no player caused.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    # Chosen by the client, so that a repeated request is not applied twice.
    action_id: Mapped[UUID | None]
    event_type: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[CreatedAt]
