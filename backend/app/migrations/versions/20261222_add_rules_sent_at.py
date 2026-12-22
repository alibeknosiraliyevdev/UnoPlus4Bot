"""remember who got the rules

Revision ID: 9e1f3c5a7b20
Revises: 2b8d4e7f9a16
Create Date: 2026-12-22 10:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "9e1f3c5a7b20"
down_revision: str | None = "2b8d4e7f9a16"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("rules_sent_at", sa.DateTime(timezone=True), nullable=True))
    # People who came before already know the game. They can ask with /rules.
    op.execute("UPDATE users SET rules_sent_at = now()")


def downgrade() -> None:
    op.drop_column("users", "rules_sent_at")
