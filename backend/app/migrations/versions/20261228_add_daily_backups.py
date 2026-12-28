"""remember which backups went out

Revision ID: e7b2c9d4f618
Revises: c4e8a1b7d350
Create Date: 2026-12-28 18:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "e7b2c9d4f618"
down_revision: str | None = "c4e8a1b7d350"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "daily_backups",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column(
            "sent_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("day", name=op.f("pk_daily_backups")),
    )


def downgrade() -> None:
    op.drop_table("daily_backups")
