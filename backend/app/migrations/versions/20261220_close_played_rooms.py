"""close played rooms

A room is now for one game. Rooms that were open for another one would stay open.

Revision ID: 9d4c1e7a52b8
Revises: e52b7d10c9af
Create Date: 2026-12-20 18:00:00
"""

from alembic import op

revision: str = "9d4c1e7a52b8"
down_revision: str | None = "e52b7d10c9af"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.execute(
        "UPDATE game_rooms SET status = 'closed' WHERE status = 'open'"
        " AND EXISTS (SELECT 1 FROM games WHERE games.room_id = game_rooms.id)"
    )


def downgrade() -> None:
    pass
