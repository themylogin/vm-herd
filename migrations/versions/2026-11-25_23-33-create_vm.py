"""create vm

Revision ID: 60c827837069
Revises:
Create Date: 2026-11-25 23:33:33.136716

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "60c827837069"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vm",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ip", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("vm")
