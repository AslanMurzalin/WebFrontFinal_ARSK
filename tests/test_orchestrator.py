import asyncio
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from webfront.db import Base
from webfront.models import OrchestratorRun
from webfront.orchestrator import (
    Budget,
    BudgetExceeded,
    GitHubCli,
    GitWorktreeManager,
    InvalidTransition,
    Node,
    Orchestrator,
    RunStatus,
    StepResult,
)


async def _engine_and_sessions():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    sessions = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def create_tables() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    await create_tables()
    return engine, sessions


def test_orchestrator_persists_graph_usage_and_production_gate() -> None:
    async def exercise() -> None:
        engine, sessions = await _engine_and_sessions()
        completed_nodes: list[Node] = []

        async def handle(context):
            completed_nodes.append(context.node)
            context.usage.reserve(100, Decimal("0.05"))
            context.usage.record(40, Decimal("0.02"))
            context.usage.release_unused_reservation()
            return StepResult(f"completed {context.node.value}")

        handlers = {node: handle for node in Node if node not in {Node.HUMAN_APPROVAL, Node.COMPLETE}}
        handlers[Node.PROMOTE_PROD] = handle
        runner = Orchestrator(sessions, handlers)
        run_id = await runner.create_run(
            issue_number=75,
            branch_name="feature/75-orchestrator-run",
            worktree_path="C:/worktrees/issue-75",
            budget=Budget(max_retries=2, max_tokens=10_000, max_cost_usd=Decimal("1.00")),
        )

        run = await runner.run_until_blocked(run_id)
        assert run.status == RunStatus.AWAITING_APPROVAL.value
        assert run.node == Node.HUMAN_APPROVAL.value
        assert len(completed_nodes) == 7
        assert run.tokens_used == 280
        assert Decimal(str(run.cost_used_usd)) == Decimal("0.14")
        assert len(await runner.list_events(run_id)) == 7

        with pytest.raises(InvalidTransition):
            await runner.run_one_step(run_id)

        await runner.approve_for_prod(run_id, "human-reviewer", "QA and PR evidence reviewed")
        run = await runner.run_until_blocked(run_id)
        assert run.status == RunStatus.COMPLETE.value
        assert run.node == Node.COMPLETE.value

        events = await runner.list_events(run_id)
        approvals = [event for event in events if event.outcome == "APPROVED"]
        assert len(approvals) == 1
        assert approvals[0].approver == "human-reviewer"
        assert approvals[0].detail == "QA and PR evidence reviewed"
        await engine.dispose()

    import pytest

    asyncio.run(exercise())


def test_orchestrator_budget_rejection_happens_before_handler_side_effect() -> None:
    async def exercise() -> None:
        engine, sessions = await _engine_and_sessions()
        external_calls: list[str] = []

        async def over_budget(context):
            context.usage.reserve(101, Decimal("0.10"))
            external_calls.append("should not execute")
            return StepResult()

        runner = Orchestrator(sessions, {Node.INTAKE: over_budget})
        run_id = await runner.create_run(
            75,
            "feature/75-orchestrator-budget",
            "C:/worktrees/issue-75-budget",
            Budget(max_tokens=100, max_cost_usd=Decimal("1.00")),
        )
        run = await runner.run_one_step(run_id)
        assert run.status == RunStatus.FAILED.value
        assert external_calls == []
        events = await runner.list_events(run_id)
        assert events[0].outcome == "FAILED"
        assert "token budget" in events[0].detail
        await engine.dispose()

    asyncio.run(exercise())


def test_orchestrator_cost_budget_rejection_happens_before_handler_side_effect() -> None:
    async def exercise() -> None:
        engine, sessions = await _engine_and_sessions()
        external_calls: list[str] = []

        async def over_budget(context):
            context.usage.reserve(10, Decimal("1.01"))
            external_calls.append("should not execute")
            return StepResult()

        runner = Orchestrator(sessions, {Node.INTAKE: over_budget})
        run_id = await runner.create_run(
            75,
            "feature/75-orchestrator-cost-budget",
            "C:/worktrees/issue-75-cost-budget",
            Budget(max_tokens=100, max_cost_usd=Decimal("1.00")),
        )
        run = await runner.run_one_step(run_id)
        assert run.status == RunStatus.FAILED.value
        assert external_calls == []
        events = await runner.list_events(run_id)
        assert "USD cost budget" in events[0].detail
        await engine.dispose()

    asyncio.run(exercise())


def test_orchestrator_charges_unreported_reservation_and_fails_closed() -> None:
    async def exercise() -> None:
        engine, sessions = await _engine_and_sessions()

        async def forget_to_report_usage(context):
            context.usage.reserve(100, Decimal("0.50"))
            return StepResult("adapter omitted actual usage")

        runner = Orchestrator(sessions, {Node.INTAKE: forget_to_report_usage})
        run_id = await runner.create_run(
            75,
            "feature/75-orchestrator-unreported",
            "C:/worktrees/issue-75-unreported",
            Budget(max_tokens=100, max_cost_usd=Decimal("1.00")),
        )
        run = await runner.run_one_step(run_id)
        assert run.status == RunStatus.FAILED.value
        assert run.tokens_used == 100
        assert Decimal(str(run.cost_used_usd)) == Decimal("0.50")
        events = await runner.list_events(run_id)
        assert "unreported reserved usage" in events[0].detail
        await engine.dispose()

    asyncio.run(exercise())


def test_orchestrator_retry_budget_and_expired_lease_recovery() -> None:
    async def exercise() -> None:
        engine, sessions = await _engine_and_sessions()
        calls = 0

        async def flaky(context):
            nonlocal calls
            calls += 1
            if calls < 3:
                raise RuntimeError("temporary adapter failure")
            return StepResult("recovered")

        runner = Orchestrator(sessions, {Node.INTAKE: flaky})
        run_id = await runner.create_run(
            75,
            "feature/75-orchestrator-retries",
            "C:/worktrees/issue-75-retries",
            Budget(max_retries=2),
        )
        first = await runner.run_one_step(run_id)
        second = await runner.run_one_step(run_id)
        third = await runner.run_one_step(run_id)
        assert [first.status, second.status] == [RunStatus.READY.value, RunStatus.READY.value]
        assert third.node == Node.PM_SPEC.value
        assert calls == 3

        async with sessions() as session, session.begin():
            run = await session.get(OrchestratorRun, run_id)
            run.status = RunStatus.RUNNING.value
            run.lease_expires_at = utcnow() - timedelta(seconds=1)

        assert await runner.recover_expired_leases() == 1
        recovered = await runner.get_run(run_id)
        assert recovered.status == RunStatus.FAILED.value
        events = await runner.list_events(run_id)
        assert events[-1].outcome == "LEASE_EXPIRED"
        await engine.dispose()

    from datetime import timedelta
    from webfront.orchestrator import utcnow
    asyncio.run(exercise())


def test_github_cli_builds_close_issue_evidence_and_uses_argv(monkeypatch) -> None:
    import webfront.orchestrator as module

    calls: list[list[str]] = []

    class Completed:
        stdout = "https://github.com/example/qazcord/issues/75\n"

    def fake_run(argv, **kwargs):
        calls.append(argv)
        assert kwargs["check"] is True
        if argv[1:3] == ["issue", "view"]:
            Completed.stdout = "https://github.com/example/qazcord/issues/75\n"
        elif argv[1:3] == ["issue", "create"]:
            Completed.stdout = "https://github.com/example/qazcord/issues/75\n"
        else:
            Completed.stdout = "https://github.com/example/qazcord/pull/90\n"
        return Completed()

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    client = GitHubCli("example/qazcord")
    assert client.create_issue("Add orchestrator", "Implement durable runs") == (
        75,
        "https://github.com/example/qazcord/issues/75",
    )
    assert client.issue_url(75).endswith("/issues/75")
    client.create_evidence_pr(75, "feature/75-orchestrator-run", "Implement runner", "pytest: passed")
    pr_args = calls[-1]
    assert "Closes #75" in pr_args[pr_args.index("--body") + 1]
    assert "pytest: passed" in pr_args[pr_args.index("--body") + 1]
    assert "--draft" in pr_args


def test_worktree_manager_creates_unique_issue_branch_with_safe_paths(monkeypatch, tmp_path: Path) -> None:
    import webfront.orchestrator as module

    repository = tmp_path / "repo"
    repository.mkdir()
    worktrees = tmp_path / "worktrees"
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return None

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    manager = GitWorktreeManager(repository, worktrees)
    run_id = uuid4()
    branch, path = manager.create(75, run_id, issue_type="feature", slug="orchestrator")
    assert branch == f"feature/75-orchestrator-{str(run_id)[:8]}"
    assert path.parent == worktrees.resolve()
    assert calls[0][-1] == "main"
    assert "worktree" in calls[0]
    assert "add" in calls[0]
