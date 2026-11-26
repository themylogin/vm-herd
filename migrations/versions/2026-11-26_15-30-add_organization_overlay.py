"""add organization overlay

Revision ID: 0ef7339c3c44
Revises: a1c4e7b9d2f6
Create Date: 2026-11-26 15:30:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0ef7339c3c44"
down_revision: Union[str, Sequence[str], None] = "a1c4e7b9d2f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.add_column(sa.Column("overlay", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.drop_column("overlay")
