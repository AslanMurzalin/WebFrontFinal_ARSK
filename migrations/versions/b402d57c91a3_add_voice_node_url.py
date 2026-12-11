"""Add the optional custom voice node URL to guilds.

Revision ID: b402d57c91a3
Revises: fa9ee6c4e919
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "b402d57c91a3"
down_revision: Union[str, None] = "fa9ee6c4e919"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_BASE_TABLES = {
    "users",
    "refresh_tokens",
    "guilds",
    "guild_members",
    "invites",
    "channels",
    "messages",
    "attachments",
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    missing_tables = _BASE_TABLES - set(inspector.get_table_names())
    if missing_tables:
        missing = ", ".join(sorted(missing_tables))
        raise RuntimeError(
            "Cannot adopt this database as the initial schema; missing tables: " + missing
        )

    columns = {column["name"] for column in inspector.get_columns("guilds")}
    if "voice_node_url" not in columns:
        op.add_column("guilds", sa.Column("voice_node_url", sa.Text(), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("guilds")}
    if "voice_node_url" in columns:
        op.drop_column("guilds", "voice_node_url")
