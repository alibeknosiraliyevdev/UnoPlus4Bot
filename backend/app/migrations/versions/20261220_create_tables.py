"""create tables

Revision ID: f78d269db291
Revises:
Create Date: 2026-12-20 02:30:28.864044
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f78d269db291"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("first_name", sa.Text(), nullable=False),
        sa.Column("last_name", sa.Text(), nullable=True),
        sa.Column("username", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("telegram_id", name=op.f("uq_users_telegram_id")),
    )
    op.create_table(
        "game_rooms",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "mode",
            sa.Enum(
                "private",
                "group",
                name="mode",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column("telegram_chat_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "open",
                "playing",
                "closed",
                name="status",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            server_default="open",
            nullable=False,
        ),
        sa.Column("max_players", sa.SmallInteger(), server_default="10", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(mode = 'group') = (telegram_chat_id IS NOT NULL)",
            name=op.f("ck_game_rooms_chat_only_for_group"),
        ),
        sa.CheckConstraint(
            "max_players BETWEEN 2 AND 10", name=op.f("ck_game_rooms_max_players_range")
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name=op.f("fk_game_rooms_owner_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_rooms")),
    )
    op.create_index(op.f("ix_game_rooms_owner_id"), "game_rooms", ["owner_id"], unique=False)
    op.create_index(
        op.f("ix_game_rooms_telegram_chat_id"), "game_rooms", ["telegram_chat_id"], unique=False
    )
    op.create_table(
        "user_achievements",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column(
            "earned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_achievements_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "code", name=op.f("pk_user_achievements")),
    )
    op.create_table(
        "user_statistics",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("games_played", sa.Integer(), server_default="0", nullable=False),
        sa.Column("wins", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_score", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "total_score >= 0", name=op.f("ck_user_statistics_total_score_not_negative")
        ),
        sa.CheckConstraint(
            "wins >= 0 AND wins <= games_played", name=op.f("ck_user_statistics_wins_range")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_statistics_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_statistics")),
    )
    op.create_index(
        "ix_user_statistics_ranking", "user_statistics", ["wins", "total_score"], unique=False
    )
    op.create_table(
        "game_players",
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("seat", sa.SmallInteger(), nullable=False),
        sa.Column(
            "joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("seat BETWEEN 0 AND 9", name=op.f("ck_game_players_seat_range")),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["game_rooms.id"],
            name=op.f("fk_game_players_room_id_game_rooms"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_game_players_user_id_users")
        ),
        sa.PrimaryKeyConstraint("room_id", "user_id", name=op.f("pk_game_players")),
    )
    op.create_index(op.f("ix_game_players_user_id"), "game_players", ["user_id"], unique=False)
    op.create_index(
        "uq_game_players_taken_seat",
        "game_players",
        ["room_id", "seat"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL"),
    )
    op.create_table(
        "games",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "finished",
                "aborted",
                name="status",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            server_default="active",
            nullable=False,
        ),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("snapshot_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status = 'active') = (finished_at IS NULL)", name=op.f("ck_games_finished_at_set")
        ),
        sa.CheckConstraint(
            "snapshot_version >= 0", name=op.f("ck_games_snapshot_version_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["game_rooms.id"], name=op.f("fk_games_room_id_game_rooms")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_games")),
    )
    op.create_index(op.f("ix_games_room_id"), "games", ["room_id"], unique=False)
    op.create_index(
        "uq_games_active_room",
        "games",
        ["room_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "room_invitations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["game_rooms.id"],
            name=op.f("fk_room_invitations_room_id_game_rooms"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_invitations")),
        sa.UniqueConstraint("code", name=op.f("uq_room_invitations_code")),
    )
    op.create_index(
        op.f("ix_room_invitations_room_id"), "room_invitations", ["room_id"], unique=False
    )
    op.create_table(
        "game_history",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("sequence >= 0", name=op.f("ck_game_history_sequence_not_negative")),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_game_history_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_game_history_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_history")),
        sa.UniqueConstraint("game_id", "sequence", name=op.f("uq_game_history_game_id_sequence")),
    )
    op.create_index(op.f("ix_game_history_user_id"), "game_history", ["user_id"], unique=False)
    op.create_table(
        "game_results",
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("placement", sa.SmallInteger(), nullable=False),
        sa.Column("score", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "placement BETWEEN 1 AND 10", name=op.f("ck_game_results_placement_range")
        ),
        sa.CheckConstraint("score >= 0", name=op.f("ck_game_results_score_not_negative")),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_game_results_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_game_results_user_id_users")
        ),
        sa.PrimaryKeyConstraint("game_id", "user_id", name=op.f("pk_game_results")),
    )
    op.create_index(op.f("ix_game_results_user_id"), "game_results", ["user_id"], unique=False)
    op.create_index(
        "uq_game_results_winner",
        "game_results",
        ["game_id"],
        unique=True,
        postgresql_where=sa.text("placement = 1"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_game_results_winner",
        table_name="game_results",
        postgresql_where=sa.text("placement = 1"),
    )
    op.drop_index(op.f("ix_game_results_user_id"), table_name="game_results")
    op.drop_table("game_results")
    op.drop_index(op.f("ix_game_history_user_id"), table_name="game_history")
    op.drop_table("game_history")
    op.drop_index(op.f("ix_room_invitations_room_id"), table_name="room_invitations")
    op.drop_table("room_invitations")
    op.drop_index(
        "uq_games_active_room", table_name="games", postgresql_where=sa.text("status = 'active'")
    )
    op.drop_index(op.f("ix_games_room_id"), table_name="games")
    op.drop_table("games")
    op.drop_index(
        "uq_game_players_taken_seat",
        table_name="game_players",
        postgresql_where=sa.text("left_at IS NULL"),
    )
    op.drop_index(op.f("ix_game_players_user_id"), table_name="game_players")
    op.drop_table("game_players")
    op.drop_index("ix_user_statistics_ranking", table_name="user_statistics")
    op.drop_table("user_statistics")
    op.drop_table("user_achievements")
    op.drop_index(op.f("ix_game_rooms_telegram_chat_id"), table_name="game_rooms")
    op.drop_index(op.f("ix_game_rooms_owner_id"), table_name="game_rooms")
    op.drop_table("game_rooms")
    op.drop_table("users")
