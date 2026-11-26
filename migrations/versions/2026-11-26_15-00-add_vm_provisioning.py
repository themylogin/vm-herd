"""add vm provisioning

Revision ID: a1c4e7b9d2f6
Revises: 7f3a9c1d5e02
Create Date: 2026-11-26 15:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1c4e7b9d2f6"
down_revision: Union[str, Sequence[str], None] = "7f3a9c1d5e02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite cannot add a NOT NULL column to a table with rows without a default; the dev rows get the template value.
    with op.batch_alter_table("vm") as batch_op:
        batch_op.add_column(sa.Column("workdir", sa.String(), nullable=False, server_default="/root/work"))
        batch_op.add_column(sa.Column("provision_state", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("provision_output", sa.Text(), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.drop_column("provision_output")
        batch_op.drop_column("provision_state")
        batch_op.drop_column("workdir")
