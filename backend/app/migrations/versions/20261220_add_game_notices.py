"""add game notices

Revision ID: e52b7d10c9af
Revises: a3f09b6c21d8
Create Date: 2026-12-20 16:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "e52b7d10c9af"
down_revision: str | None = "a3f09b6c21d8"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "game_notices",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_game_notices_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_notices")),
    )
    op.create_index(
        "ix_game_rooms_open",
        "game_rooms",
        ["updated_at"],
        postgresql_where=sa.text("status = 'open'"),
    )


def downgrade() -> None:
    op.drop_index("ix_game_rooms_open", table_name="game_rooms")
    op.drop_table("game_notices")
