"""add startup id to opportunities

Revision ID: d40d942c6147
Revises: 6fd705f6093d
Create Date: 2026-10-16 19:17:41.699673

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd40d942c6147'
down_revision: Union[str, Sequence[str], None] = '6fd705f6093d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("opportunities") as batch_op:
        batch_op.add_column(
            sa.Column("startup_id", sa.Integer(), nullable=True)
        )
        batch_op.create_index(
            "ix_opportunities_startup_id",
            ["startup_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_opportunities_startup_id",
            "startups",
            ["startup_id"],
            ["id"],
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("opportunities") as batch_op:
        batch_op.drop_constraint(
            "fk_opportunities_startup_id",
            type_="foreignkey",
        )
        batch_op.drop_index("ix_opportunities_startup_id")
        batch_op.drop_column("startup_id")
