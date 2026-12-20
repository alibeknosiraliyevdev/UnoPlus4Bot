"""add quick rooms

Revision ID: 7c1d52a90e4b
Revises: 4164eff121ba
Create Date: 2026-12-20 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "7c1d52a90e4b"
down_revision: str | None = "4164eff121ba"
branch_labels: str | None = None
depends_on: str | None = None


def _set_modes(modes: str) -> None:
    # Alembic does not notice new enum values by itself.
    op.drop_constraint(op.f("ck_game_rooms_mode"), "game_rooms", type_="check")
    op.create_check_constraint(op.f("ck_game_rooms_mode"), "game_rooms", f"mode IN ({modes})")


def upgrade() -> None:
    _set_modes("'private', 'group', 'quick'")
    op.add_column("game_rooms", sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "game_players",
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("game_players", "last_seen_at")
    op.drop_column("game_rooms", "starts_at")
    # Keeps the results of quick games.
    op.execute("UPDATE game_rooms SET mode = 'private' WHERE mode = 'quick'")
    _set_modes("'private', 'group'")
