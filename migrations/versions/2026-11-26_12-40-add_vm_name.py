"""add vm name

Revision ID: 4d9e1b7a2c35
Revises: c200bed58806
Create Date: 2026-11-26 12:40:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "4d9e1b7a2c35"
down_revision: Union[str, Sequence[str], None] = "c200bed58806"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite cannot add a NOT NULL column to a table with rows without a default; the sync overwrites it on start.
    with op.batch_alter_table("organization") as batch_op:
        batch_op.add_column(sa.Column("type", sa.String(), nullable=False, server_default="cattle"))
        batch_op.add_column(sa.Column("dst", sa.String(), nullable=False, server_default="/"))
    with op.batch_alter_table("vm") as batch_op:
        batch_op.add_column(sa.Column("name", sa.String(), nullable=True))
    op.execute("UPDATE vm SET name = ip")
    with op.batch_alter_table("vm") as batch_op:
        batch_op.alter_column("name", nullable=False)
        batch_op.alter_column("ip", nullable=True)
        batch_op.create_unique_constraint("uq_vm_organization_id_name", ["organization_id", "name"])


def downgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.drop_constraint("uq_vm_organization_id_name", type_="unique")
        batch_op.alter_column("ip", nullable=False)
        batch_op.drop_column("name")
    with op.batch_alter_table("organization") as batch_op:
        batch_op.drop_column("dst")
        batch_op.drop_column("type")
