"""add organization template

Revision ID: 7f3a9c1d5e02
Revises: 4d9e1b7a2c35
Create Date: 2026-11-26 14:10:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "7f3a9c1d5e02"
down_revision: Union[str, Sequence[str], None] = "4d9e1b7a2c35"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite cannot add a NOT NULL column to a table with rows without a default; the sync overwrites it on start.
    with op.batch_alter_table("organization") as batch_op:
        batch_op.add_column(sa.Column("template", sa.String(), nullable=False, server_default="*"))


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.drop_column("template")
