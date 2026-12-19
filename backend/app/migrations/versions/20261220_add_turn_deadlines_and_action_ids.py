"""add turn deadlines and action ids

Revision ID: 4164eff121ba
Revises: f78d269db291
Create Date: 2026-12-20 02:49:37.721257
"""

import sqlalchemy as sa
from alembic import op

revision: str = "4164eff121ba"
down_revision: str | None = "f78d269db291"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("game_history", sa.Column("action_id", sa.Uuid(), nullable=True))
    op.create_unique_constraint(
        op.f("uq_game_history_game_id_user_id_action_id"),
        "game_history",
        ["game_id", "user_id", "action_id"],
    )
    op.add_column(
        "games", sa.Column("decision_deadline", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("games", "decision_deadline")
    op.drop_constraint(
        op.f("uq_game_history_game_id_user_id_action_id"), "game_history", type_="unique"
    )
    op.drop_column("game_history", "action_id")
