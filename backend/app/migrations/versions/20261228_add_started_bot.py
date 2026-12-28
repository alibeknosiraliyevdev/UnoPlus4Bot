"""remember who started the bot and who opened the Mini App

Revision ID: c4e8a1b7d350
Revises: 8a3f6b1d2e47
Create Date: 2026-12-28 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision: str = "c4e8a1b7d350"
down_revision: str | None = "8a3f6b1d2e47"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("started_bot", sa.Boolean(), nullable=True))
    op.add_column(
        "users", sa.Column("opened_app", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    # The rules go out on the first Start. Everyone who came before that existed was marked at one
    # moment, the earliest there is: whether they pressed Start is not known and stays NULL.
    op.execute(
        "UPDATE users SET started_bot = rules_sent_at IS NOT NULL WHERE rules_sent_at IS NULL"
        " OR rules_sent_at > (SELECT min(rules_sent_at) FROM users)"
    )
    # Only the Mini App is told the photo.
    op.execute("UPDATE users SET opened_app = true WHERE photo_url IS NOT NULL")


def downgrade() -> None:
    op.drop_column("users", "opened_app")
    op.drop_column("users", "started_bot")
