"""add organization mounts

Revision ID: 9f745789fb3b
Revises: 3b39eeb3c453
Create Date: 2026-11-30 14:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "9f745789fb3b"
down_revision: Union[str, Sequence[str], None] = "3b39eeb3c453"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.add_column(sa.Column("mounts", sa.Text(), nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.drop_column("mounts")
