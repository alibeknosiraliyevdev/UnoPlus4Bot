"""add room messages

Revision ID: 7c3e85a1f2d9
Revises: 4f2a9c61d0b3
Create Date: 2026-12-21 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "7c3e85a1f2d9"
down_revision: str | None = "4f2a9c61d0b3"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "room_messages",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["game_rooms.id"],
            name=op.f("fk_room_messages_room_id_game_rooms"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_room_messages_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_messages")),
    )
    op.create_index("ix_room_messages_room_id_id", "room_messages", ["room_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_room_messages_room_id_id", table_name="room_messages")
    op.drop_table("room_messages")
