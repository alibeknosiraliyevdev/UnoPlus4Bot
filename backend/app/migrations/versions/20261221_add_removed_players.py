"""let room owners remove players

Revision ID: 4f2a9c61d0b3
Revises: b61f0c83d7e4
Create Date: 2026-12-21 10:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "4f2a9c61d0b3"
down_revision: str | None = "b61f0c83d7e4"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "game_players", sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("game_players", "removed_at")
