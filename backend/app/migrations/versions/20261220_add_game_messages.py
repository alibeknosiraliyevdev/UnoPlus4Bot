"""add game messages

Revision ID: b61f0c83d7e4
Revises: 9d4c1e7a52b8
Create Date: 2026-12-20 19:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "b61f0c83d7e4"
down_revision: str | None = "9d4c1e7a52b8"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "game_messages",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_game_messages_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_game_messages_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_messages")),
    )
    op.create_index("ix_game_messages_game_id_id", "game_messages", ["game_id", "id"])


def downgrade() -> None:
    op.drop_table("game_messages")
