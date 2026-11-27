"""add active flags

Revision ID: 3b39eeb3c453
Revises: 5b8d2e6f1a93
Create Date: 2026-11-27 11:11:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "3b39eeb3c453"
down_revision: Union[str, Sequence[str], None] = "5b8d2e6f1a93"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ("organization", "vm"):
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    for table in ("organization", "vm"):
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_column("active")
