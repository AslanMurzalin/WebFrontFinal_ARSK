"""Persist orchestrator state, budgets, and append-only run evidence.

Revision ID: c361be1d74a2
Revises: c7f14a8d92b1
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c361be1d74a2"
down_revision: Union[str, None] = "c7f14a8d92b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "orchestrator_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("issue_number", sa.Integer(), nullable=False),
        sa.Column("branch_name", sa.String(length=255), nullable=False),
        sa.Column("worktree_path", sa.Text(), nullable=False),
        sa.Column("node", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("token_budget", sa.Integer(), nullable=False),
        sa.Column("tokens_used", sa.Integer(), nullable=False),
        sa.Column("cost_budget_usd", sa.Numeric(12, 6), nullable=False),
        sa.Column("cost_used_usd", sa.Numeric(12, 6), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "orchestrator_run_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("node", sa.String(length=40), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Numeric(12, 6), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("approver", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["orchestrator_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_orchestrator_run_events_run_id", "orchestrator_run_events", ["run_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_orchestrator_run_events_run_id", table_name="orchestrator_run_events")
    op.drop_table("orchestrator_run_events")
    op.drop_table("orchestrator_runs")
