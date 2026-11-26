"""add organization

Revision ID: c200bed58806
Revises: 60c827837069
Create Date: 2026-11-26 01:11:47.443960

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c200bed58806"
down_revision: Union[str, Sequence[str], None] = "60c827837069"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organization",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    with op.batch_alter_table("vm") as batch_op:
        batch_op.add_column(sa.Column("organization_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key("fk_vm_organization_id", "organization", ["organization_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("vm") as batch_op:
        batch_op.drop_constraint("fk_vm_organization_id", type_="foreignkey")
        batch_op.drop_column("organization_id")
    op.drop_table("organization")
