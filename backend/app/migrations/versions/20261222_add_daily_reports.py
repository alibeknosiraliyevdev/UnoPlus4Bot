"""remember which daily reports went out

Revision ID: 8a3f6b1d2e47
Revises: 5c7d9e2f4a61
Create Date: 2026-12-22 14:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "8a3f6b1d2e47"
down_revision: str | None = "5c7d9e2f4a61"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "daily_reports",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column(
            "sent_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("day", name=op.f("pk_daily_reports")),
    )


def downgrade() -> None:
    op.drop_table("daily_reports")
