"""add vm template

Revision ID: cd4114e0e383
Revises: 9f745789fb3b
Create Date: 2026-12-01 15:54:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "cd4114e0e383"
down_revision: Union[str, Sequence[str], None] = "9f745789fb3b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.add_column(sa.Column("template", sa.String(), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.drop_column("template")
