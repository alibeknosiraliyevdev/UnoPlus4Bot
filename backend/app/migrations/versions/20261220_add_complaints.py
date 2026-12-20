"""add complaints

Revision ID: a3f09b6c21d8
Revises: 7c1d52a90e4b
Create Date: 2026-12-20 14:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "a3f09b6c21d8"
down_revision: str | None = "7c1d52a90e4b"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "complaints",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_complaints_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaints")),
    )
    op.create_index(op.f("ix_complaints_user_id"), "complaints", ["user_id"])


def downgrade() -> None:
    op.drop_table("complaints")
