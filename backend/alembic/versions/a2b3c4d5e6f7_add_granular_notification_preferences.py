"""add granular notification preferences

Revision ID: a2b3c4d5e6f7
Revises: f1a2b3c4d5e6
Create Date: 2026-12-20 18:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a2b3c4d5e6f7"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "notification_preferences",
        sa.Column(
            "frequency",
            sa.String(length=20),
            server_default="daily",
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column(
            "min_match_score",
            sa.Integer(),
            server_default="60",
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column(
            "include_deadlines",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column(
            "include_followups",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column(
            "include_matches",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        "notification_preferences",
        sa.Column("last_sent_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("notification_preferences", "last_sent_at")
    op.drop_column("notification_preferences", "include_matches")
    op.drop_column("notification_preferences", "include_followups")
    op.drop_column("notification_preferences", "include_deadlines")
    op.drop_column("notification_preferences", "min_match_score")
    op.drop_column("notification_preferences", "frequency")
