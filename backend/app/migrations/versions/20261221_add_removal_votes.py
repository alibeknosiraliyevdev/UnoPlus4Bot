"""add votes to remove absent players

Revision ID: 2b8d4e7f9a16
Revises: 7c3e85a1f2d9
Create Date: 2026-12-21 14:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "2b8d4e7f9a16"
down_revision: str | None = "7c3e85a1f2d9"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "removal_votes",
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("voter_id", sa.BigInteger(), nullable=False),
        sa.Column("last_action", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_removal_votes_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_id"], ["users.id"], name=op.f("fk_removal_votes_target_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["voter_id"], ["users.id"], name=op.f("fk_removal_votes_voter_id_users")
        ),
        sa.PrimaryKeyConstraint("game_id", "target_id", "voter_id", name=op.f("pk_removal_votes")),
    )


def downgrade() -> None:
    op.drop_table("removal_votes")
