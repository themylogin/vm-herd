"""add organization claude_env

Revision ID: 945fa99ed5e9
Revises: cd4114e0e383
Create Date: 2026-12-10 13:09:07.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "945fa99ed5e9"
down_revision: Union[str, Sequence[str], None] = "cd4114e0e383"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.add_column(sa.Column("claude_env", sa.Text(), nullable=False, server_default="{}"))


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.drop_column("claude_env")
