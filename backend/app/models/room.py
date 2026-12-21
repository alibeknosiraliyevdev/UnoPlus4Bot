"""Rooms, their members and invitations."""

from datetime import datetime
from enum import StrEnum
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
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, TimestampMixin, text_enum


class RoomMode(StrEnum):
    PRIVATE = "private"
    GROUP = "group"
    # Strangers who pressed "quick play".
    QUICK = "quick"


class RoomStatus(StrEnum):
    OPEN = "open"
    PLAYING = "playing"
    CLOSED = "closed"


class GameRoom(TimestampMixin, Base):
    """Where players gather for a game. Except in quick rooms, they can then play another one."""

    __tablename__ = "game_rooms"
    __table_args__ = (
        CheckConstraint("max_players BETWEEN 2 AND 10", name="max_players_range"),
        CheckConstraint(
            "(mode = 'group') = (telegram_chat_id IS NOT NULL)", name="chat_only_for_group"
        ),
        # The clock looks through the open rooms every second.
        Index("ix_game_rooms_open", "updated_at", postgresql_where=text("status = 'open'")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    mode: Mapped[RoomMode] = mapped_column(text_enum(RoomMode, "mode"))
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    status: Mapped[RoomStatus] = mapped_column(
        text_enum(RoomStatus, "status"), server_default=RoomStatus.OPEN.value
    )
    max_players: Mapped[int] = mapped_column(SmallInteger, server_default="10")
    # Quick rooms only: when the game starts by itself. Empty until enough players have come.
    starts_at: Mapped[datetime | None]


class GamePlayer(Base):
    """A user's membership in a room. Someone who comes back reuses their row."""

    __tablename__ = "game_players"
    __table_args__ = (
        CheckConstraint("seat BETWEEN 0 AND 9", name="seat_range"),
        # A seat becomes free when its player leaves.
        Index(
            "uq_game_players_taken_seat",
            "room_id",
            "seat",
            unique=True,
            postgresql_where=text("left_at IS NULL"),
        ),
    )

    room_id: Mapped[UUID] = mapped_column(
        ForeignKey("game_rooms.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    seat: Mapped[int] = mapped_column(SmallInteger)
    joined_at: Mapped[CreatedAt]
    left_at: Mapped[datetime | None]
    # Removed by the owner, who does not want them back. They cannot join the room again.
    removed_at: Mapped[datetime | None]
    # Kept up to date only while waiting in a quick room.
    last_seen_at: Mapped[CreatedAt]


class RoomMessage(Base):
    """What a player wrote to the others while waiting in the room. Deleted when the room closes."""

    __tablename__ = "room_messages"
    __table_args__ = (Index("ix_room_messages_room_id_id", "room_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    room_id: Mapped[UUID] = mapped_column(ForeignKey("game_rooms.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[CreatedAt]


class RoomInvitation(Base):
    __tablename__ = "room_invitations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    room_id: Mapped[UUID] = mapped_column(
        ForeignKey("game_rooms.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(32), unique=True)
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime | None]
