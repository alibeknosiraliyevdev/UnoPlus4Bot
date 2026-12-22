"""remember on which days people were active

Revision ID: 5c7d9e2f4a61
Revises: 9e1f3c5a7b20
Create Date: 2026-12-22 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "5c7d9e2f4a61"
down_revision: str | None = "9e1f3c5a7b20"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "user_activity",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_activity_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "day", name=op.f("pk_user_activity")),
    )
    op.create_index("ix_user_activity_day", "user_activity", ["day"])


def downgrade() -> None:
    op.drop_index("ix_user_activity_day", table_name="user_activity")
    op.drop_table("user_activity")
