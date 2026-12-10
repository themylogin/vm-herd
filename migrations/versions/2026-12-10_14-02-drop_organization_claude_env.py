"""drop organization claude_env

Revision ID: bbb46216eb29
Revises: 945fa99ed5e9
Create Date: 2026-12-10 14:02:29.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "bbb46216eb29"
down_revision: Union[str, Sequence[str], None] = "945fa99ed5e9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.drop_column("claude_env")


def downgrade() -> None:
    with op.batch_alter_table("organization") as batch_op:
        batch_op.add_column(sa.Column("claude_env", sa.Text(), nullable=False, server_default="{}"))
