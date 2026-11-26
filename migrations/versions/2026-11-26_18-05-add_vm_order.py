"""add vm order

Revision ID: 5b8d2e6f1a93
Revises: 0ef7339c3c44
Create Date: 2026-11-26 18:05:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "5b8d2e6f1a93"
down_revision: Union[str, Sequence[str], None] = "0ef7339c3c44"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.add_column(sa.Column("order", sa.Integer(), nullable=True))
    op.execute(
        'UPDATE vm SET "order" = '
        "(SELECT COUNT(*) FROM vm AS other WHERE other.organization_id = vm.organization_id AND other.id < vm.id)"
    )
    with op.batch_alter_table("vm") as batch_op:
        batch_op.alter_column("order", nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.drop_column("order")
