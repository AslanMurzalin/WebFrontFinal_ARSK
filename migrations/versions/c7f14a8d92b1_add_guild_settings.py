"""Add server visibility, join password hash, member limit, and admin role.

Revision ID: c7f14a8d92b1
Revises: b402d57c91a3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "c7f14a8d92b1"
down_revision: Union[str, None] = "b402d57c91a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("guilds")}
    if "is_public" not in columns:
        op.add_column("guilds", sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()))
    if "password_hash" not in columns:
        op.add_column("guilds", sa.Column("password_hash", sa.Text(), nullable=True))
    if "member_limit" not in columns:
        op.add_column("guilds", sa.Column("member_limit", sa.Integer(), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("guilds")}
    for name in ("member_limit", "password_hash", "is_public"):
        if name in columns:
            op.drop_column("guilds", name)
