"""Durable, budgeted orchestration primitives for issue-to-production runs.

The graph is deliberately adapter-driven: model, GitHub, QA, and deploy handlers
are injected by the host, while this module owns persistence, leases, retries,
resource budgets, and the mandatory production approval gate.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
import re
import subprocess
import time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from webfront.models import OrchestratorRun, OrchestratorRunEvent


class Node(StrEnum):
    INTAKE = "INTAKE"
    PM_SPEC = "PM_SPEC"
    ARCHITECT_REVIEW = "ARCHITECT_REVIEW"
    DEV = "DEV"
    QA_SECURITY = "QA_SECURITY"
    DEPLOY_DEV = "DEPLOY_DEV"
    PR_EVIDENCE = "PR_EVIDENCE"
    HUMAN_APPROVAL = "HUMAN_APPROVAL"
    PROMOTE_PROD = "PROMOTE_PROD"
    COMPLETE = "COMPLETE"


class RunStatus(StrEnum):
    READY = "READY"
    RUNNING = "RUNNING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    FAILED = "FAILED"
    COMPLETE = "COMPLETE"


NEXT_NODE: dict[Node, Node] = {
    Node.INTAKE: Node.PM_SPEC,
    Node.PM_SPEC: Node.ARCHITECT_REVIEW,
    Node.ARCHITECT_REVIEW: Node.DEV,
    Node.DEV: Node.QA_SECURITY,
    Node.QA_SECURITY: Node.DEPLOY_DEV,
    Node.DEPLOY_DEV: Node.PR_EVIDENCE,
    Node.PR_EVIDENCE: Node.HUMAN_APPROVAL,
    Node.PROMOTE_PROD: Node.COMPLETE,
}


class BudgetExceeded(RuntimeError):
    """Raised before an adapter starts work that would exceed a run budget."""


class InvalidTransition(RuntimeError):
    """Raised when a run is advanced from a state that does not allow it."""


@dataclass(frozen=True)
class Budget:
    max_retries: int = 2
    max_tokens: int = 100_000
    max_cost_usd: Decimal = Decimal("5.00")

    def __post_init__(self) -> None:
        if self.max_retries < 0 or self.max_tokens <= 0 or self.max_cost_usd <= 0:
            raise ValueError("retry, token, and cost budgets must be non-negative and positive")


class UsageMeter:
    """Require adapters to reserve worst-case usage before each metered call."""

    def __init__(self, used_tokens: int, used_cost: Decimal, budget: Budget) -> None:
        self.used_tokens = used_tokens
        self.used_cost = used_cost
        self.budget = budget
        self.reserved_tokens = 0
        self.reserved_cost = Decimal("0")
        self.tokens = 0
        self.cost = Decimal("0")
        self._reported_current_reservation = False

    def reserve(self, tokens: int, cost_usd: Decimal | str | float) -> None:
        cost = Decimal(str(cost_usd))
        if tokens < 0 or cost < 0:
            raise ValueError("usage reservations cannot be negative")
        if self.reserved_tokens or self.reserved_cost:
            raise BudgetExceeded("settle the current usage reservation before creating another")
        if self.used_tokens + self.reserved_tokens + tokens > self.budget.max_tokens:
            raise BudgetExceeded("token budget would be exceeded")
        if self.used_cost + self.reserved_cost + cost > self.budget.max_cost_usd:
            raise BudgetExceeded("USD cost budget would be exceeded")
        self.reserved_tokens += tokens
        self.reserved_cost += cost
        self._reported_current_reservation = False

    def record(self, tokens: int, cost_usd: Decimal | str | float) -> None:
        cost = Decimal(str(cost_usd))
        if tokens < 0 or cost < 0 or tokens > self.reserved_tokens or cost > self.reserved_cost:
            raise BudgetExceeded("reported usage exceeds its prior reservation")
        self.tokens += tokens
        self.cost += cost
        self.reserved_tokens -= tokens
        self.reserved_cost -= cost
        self._reported_current_reservation = True

    def assert_settled(self) -> None:
        if self.reserved_tokens or self.reserved_cost:
            raise BudgetExceeded("adapter returned with unreported reserved usage")

    def release_unused_reservation(self) -> None:
        """Release an allowance after the adapter reported its actual provider usage."""
        if not self._reported_current_reservation:
            raise BudgetExceeded("cannot release a reservation before reporting provider usage")
        self.reserved_tokens = 0
        self.reserved_cost = Decimal("0")
        self._reported_current_reservation = False

    def settle_unreported(self) -> None:
        """Charge the full reservation when an adapter fails before reporting usage."""
        self.tokens += self.reserved_tokens
        self.cost += self.reserved_cost
        self.reserved_tokens = 0
        self.reserved_cost = Decimal("0")
        self._reported_current_reservation = False


@dataclass(frozen=True)
class StepContext:
    run_id: UUID
    issue_number: int
    branch_name: str
    worktree_path: str
    node: Node
    usage: UsageMeter


@dataclass(frozen=True)
class StepResult:
    detail: str = ""


StepHandler = Callable[[StepContext], Awaitable[StepResult]]
BRANCH_TYPES = {"bugfix", "security", "feature", "infra", "load-test", "docs"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Orchestrator:
    """Execute one persisted graph step at a time with lease and budget checks."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        handlers: Mapping[Node, StepHandler],
        lease_seconds: int = 300,
    ) -> None:
        self.sessions = sessions
        self.handlers = handlers
        self.lease_seconds = lease_seconds
        self._run_locks: dict[UUID, asyncio.Lock] = {}

    async def create_run(
        self,
        issue_number: int,
        branch_name: str,
        worktree_path: str,
        budget: Budget = Budget(),
        run_id: UUID | None = None,
    ) -> UUID:
        if issue_number <= 0:
            raise ValueError("issue_number must be positive")
        branch_match = re.fullmatch(r"([a-z-]+)/([1-9][0-9]*-[a-z0-9-]+)", branch_name)
        if not branch_match or branch_match.group(1) not in BRANCH_TYPES:
            raise ValueError("branch must use <bugfix|security|feature|infra|load-test|docs>/<issue>-<slug>")
        if int(branch_match.group(2).split("-", 1)[0]) != issue_number:
            raise ValueError("branch issue number must match issue_number")
        async with self.sessions() as session, session.begin():
            run = OrchestratorRun(
                id=run_id or uuid4(),
                issue_number=issue_number,
                branch_name=branch_name,
                worktree_path=worktree_path,
                node=Node.INTAKE.value,
                status=RunStatus.READY.value,
                max_retries=budget.max_retries,
                token_budget=budget.max_tokens,
                cost_budget_usd=budget.max_cost_usd,
                cost_used_usd=Decimal("0"),
            )
            session.add(run)
            await session.flush()
            return run.id

    async def get_run(self, run_id: UUID) -> OrchestratorRun:
        async with self.sessions() as session:
            run = await session.get(OrchestratorRun, run_id)
            if run is None:
                raise KeyError(f"unknown orchestrator run: {run_id}")
            return run

    async def list_events(self, run_id: UUID) -> list[OrchestratorRunEvent]:
        async with self.sessions() as session:
            result = await session.scalars(
                select(OrchestratorRunEvent)
                .where(OrchestratorRunEvent.run_id == run_id)
                .order_by(OrchestratorRunEvent.started_at, OrchestratorRunEvent.id)
            )
            return list(result)

    async def run_one_step(self, run_id: UUID) -> OrchestratorRun:
        lock = self._run_locks.setdefault(run_id, asyncio.Lock())
        async with lock:
            return await self._run_one_step(run_id)

    async def _run_one_step(self, run_id: UUID) -> OrchestratorRun:
        now = utcnow()
        async with self.sessions() as session, session.begin():
            run = await session.scalar(
                select(OrchestratorRun).where(OrchestratorRun.id == run_id).with_for_update()
            )
            if run is None:
                raise KeyError(f"unknown orchestrator run: {run_id}")
            if run.status != RunStatus.READY.value:
                raise InvalidTransition(f"run is {run.status}; expected READY")
            if run.node == Node.HUMAN_APPROVAL.value:
                run.status = RunStatus.AWAITING_APPROVAL.value
                run.updated_at = now
                return run
            node = Node(run.node)
            if node not in self.handlers:
                raise InvalidTransition(f"no handler registered for {node.value}")
            run.status = RunStatus.RUNNING.value
            run.attempts += 1
            run.lease_expires_at = now + timedelta(seconds=self.lease_seconds)
            run.updated_at = now
            context = StepContext(
                run_id=run.id,
                issue_number=run.issue_number,
                branch_name=run.branch_name,
                worktree_path=run.worktree_path,
                node=node,
                usage=UsageMeter(
                    run.tokens_used,
                    Decimal(str(run.cost_used_usd)),
                    Budget(run.max_retries, run.token_budget, Decimal(str(run.cost_budget_usd))),
                ),
            )
            attempts = run.attempts

        started_clock = time.monotonic()
        started_at = utcnow()
        try:
            result = await self.handlers[node](context)
            context.usage.assert_settled()
            outcome = "SUCCEEDED"
            detail = result.detail[:4000]
            failure: Exception | None = None
        except Exception as exc:
            context.usage.settle_unreported()
            outcome = "FAILED"
            detail = f"{type(exc).__name__}: {exc}"[:4000]
            failure = exc

        finished_at = utcnow()
        duration_ms = max(0, round((time.monotonic() - started_clock) * 1000))
        async with self.sessions() as session, session.begin():
            run = await session.scalar(
                select(OrchestratorRun).where(OrchestratorRun.id == run_id).with_for_update()
            )
            if run is None:
                raise KeyError(f"unknown orchestrator run: {run_id}")
            if run.status != RunStatus.RUNNING.value or run.node != node.value:
                raise InvalidTransition("run lease was changed while the node handler was executing")
            tokens = context.usage.tokens
            cost = context.usage.cost
            run.tokens_used += tokens
            run.cost_used_usd = Decimal(str(run.cost_used_usd)) + cost
            if failure is None:
                next_node = NEXT_NODE[node]
                run.node = next_node.value
                run.status = (
                    RunStatus.AWAITING_APPROVAL.value
                    if next_node == Node.HUMAN_APPROVAL
                    else RunStatus.COMPLETE.value
                    if next_node == Node.COMPLETE
                    else RunStatus.READY.value
                )
            elif isinstance(failure, BudgetExceeded) or attempts > run.max_retries:
                run.status = RunStatus.FAILED.value
            else:
                run.status = RunStatus.READY.value
            run.lease_expires_at = None
            run.updated_at = finished_at
            session.add(
                OrchestratorRunEvent(
                    run_id=run.id,
                    node=node.value,
                    outcome=outcome,
                    started_at=started_at,
                    finished_at=finished_at,
                    duration_ms=duration_ms,
                    tokens=tokens,
                    cost_usd=cost,
                    detail=detail,
                )
            )
            await session.flush()
            if failure is not None and run.status == RunStatus.FAILED.value:
                return run
            if failure is not None:
                return run
            return run

    async def run_until_blocked(self, run_id: UUID) -> OrchestratorRun:
        while True:
            run = await self.get_run(run_id)
            if run.status != RunStatus.READY.value:
                return run
            run = await self.run_one_step(run_id)
            if run.status != RunStatus.READY.value:
                return run

    async def approve_for_prod(self, run_id: UUID, approver: str, reason: str) -> None:
        if not approver.strip() or not reason.strip():
            raise ValueError("approver and approval reason are required")
        now = utcnow()
        async with self.sessions() as session, session.begin():
            run = await session.scalar(
                select(OrchestratorRun).where(OrchestratorRun.id == run_id).with_for_update()
            )
            if run is None:
                raise KeyError(f"unknown orchestrator run: {run_id}")
            if run.status != RunStatus.AWAITING_APPROVAL.value or run.node != Node.HUMAN_APPROVAL.value:
                raise InvalidTransition("production approval is only valid at HUMAN_APPROVAL")
            run.node = Node.PROMOTE_PROD.value
            run.status = RunStatus.READY.value
            run.updated_at = now
            session.add(
                OrchestratorRunEvent(
                    run_id=run.id,
                    node=Node.HUMAN_APPROVAL.value,
                    outcome="APPROVED",
                    started_at=now,
                    finished_at=now,
                    duration_ms=0,
                    detail=reason.strip()[:4000],
                    approver=approver.strip()[:255],
                )
            )

    async def reject_for_prod(self, run_id: UUID, approver: str, reason: str) -> None:
        if not approver.strip() or not reason.strip():
            raise ValueError("approver and rejection reason are required")
        now = utcnow()
        async with self.sessions() as session, session.begin():
            run = await session.scalar(
                select(OrchestratorRun).where(OrchestratorRun.id == run_id).with_for_update()
            )
            if run is None:
                raise KeyError(f"unknown orchestrator run: {run_id}")
            if run.status != RunStatus.AWAITING_APPROVAL.value or run.node != Node.HUMAN_APPROVAL.value:
                raise InvalidTransition("production rejection is only valid at HUMAN_APPROVAL")
            run.status = RunStatus.FAILED.value
            run.updated_at = now
            session.add(
                OrchestratorRunEvent(
                    run_id=run.id,
                    node=Node.HUMAN_APPROVAL.value,
                    outcome="REJECTED",
                    started_at=now,
                    finished_at=now,
                    duration_ms=0,
                    detail=reason.strip()[:4000],
                    approver=approver.strip()[:255],
                )
            )

    async def recover_expired_leases(self) -> int:
        """Requeue expired handlers so a process crash cannot strand a run forever."""
        now = utcnow()
        async with self.sessions() as session, session.begin():
            runs = list(
                await session.scalars(
                    select(OrchestratorRun).where(
                        OrchestratorRun.status == RunStatus.RUNNING.value,
                        OrchestratorRun.lease_expires_at < now,
                    ).with_for_update()
                )
            )
            for run in runs:
                run.status = (
                    RunStatus.FAILED.value
                    if run.attempts > run.max_retries
                    else RunStatus.READY.value
                )
                run.lease_expires_at = None
                run.updated_at = now
                session.add(
                    OrchestratorRunEvent(
                        run_id=run.id,
                        node=run.node,
                        outcome="LEASE_EXPIRED",
                        started_at=now,
                        finished_at=now,
                        duration_ms=0,
                        detail="Handler lease expired; run recovered after process interruption.",
                    )
                )
            return len(runs)


class GitWorktreeManager:
    """Create per-issue worktrees below a configured, owned directory."""

    def __init__(self, repository: Path, worktrees_root: Path) -> None:
        self.repository = repository.resolve(strict=True)
        self.worktrees_root = worktrees_root.resolve()

    def create(
        self,
        issue_number: int,
        run_id: UUID,
        base: str = "main",
        issue_type: str = "feature",
        slug: str = "orchestrator",
    ) -> tuple[str, Path]:
        if issue_number <= 0:
            raise ValueError("issue_number must be positive")
        if issue_type not in BRANCH_TYPES:
            raise ValueError("unsupported issue type for branch name")
        normalized_slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-")
        if not normalized_slug:
            raise ValueError("slug must contain at least one alphanumeric character")
        self.worktrees_root.mkdir(parents=True, exist_ok=True)
        branch = f"{issue_type}/{issue_number}-{normalized_slug}-{str(run_id)[:8]}"
        target = (self.worktrees_root / f"issue-{issue_number}-{str(run_id)[:8]}").resolve()
        if target.parent != self.worktrees_root:
            raise ValueError("worktree target escaped the configured root")
        if target.exists():
            raise FileExistsError(target)
        subprocess.run(
            ["git", "-C", str(self.repository), "worktree", "add", "-b", branch, str(target), base],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return branch, target


class GitHubCli:
    """Small argv-only GitHub adapter; credentials stay in `gh`'s credential store."""

    def __init__(self, repository: str, timeout_seconds: int = 20) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("repository must use owner/name form")
        self.repository = repository
        self.timeout_seconds = timeout_seconds

    def _run(self, args: list[str]) -> str:
        result = subprocess.run(
            ["gh", *args, "--repo", self.repository],
            check=True,
            capture_output=True,
            text=True,
            timeout=self.timeout_seconds,
        )
        return result.stdout.strip()

    def create_issue(self, title: str, body: str, label: str = "ai-agent") -> tuple[int, str]:
        output = self._run(["issue", "create", "--title", title, "--body", body, "--label", label])
        match = re.search(r"/issues/(\d+)$", output)
        if not match:
            raise RuntimeError("gh issue create did not return a canonical issue URL")
        return int(match.group(1)), output

    def issue_url(self, issue_number: int) -> str:
        if issue_number <= 0:
            raise ValueError("issue_number must be positive")
        output = self._run(["issue", "view", str(issue_number), "--json", "url", "--jq", ".url"])
        if not re.fullmatch(r"https://github\.com/[^/]+/[^/]+/issues/\d+", output):
            raise RuntimeError("gh issue view did not return a canonical issue URL")
        return output

    def create_evidence_pr(
        self,
        issue_number: int,
        branch: str,
        title: str,
        evidence: str,
        base: str = "main",
    ) -> str:
        if issue_number <= 0:
            raise ValueError("PR requires a positive issue number")
        match = re.fullmatch(r"([a-z-]+)/([1-9][0-9]*-[a-z0-9-]+)", branch)
        if not match or match.group(1) not in BRANCH_TYPES:
            raise ValueError("PR branch must use a supported <type>/<issue>-<slug> pattern")
        if int(match.group(2).split("-", 1)[0]) != issue_number:
            raise ValueError("PR branch issue number must match issue_number")
        body = f"Closes #{issue_number}\n\n## QA evidence\n{evidence.strip()}\n"
        return self._run(
            [
                "pr",
                "create",
                "--base",
                base,
                "--head",
                branch,
                "--title",
                title,
                "--body",
                body,
                "--draft",
            ]
        )


@dataclass(frozen=True)
class RunStart:
    run_id: UUID
    issue_number: int
    issue_url: str
    branch_name: str
    worktree_path: Path


@dataclass(frozen=True)
class PhoneRunReply:
    """Safe response returned to a Telegram text/voice intake."""

    status: str
    intake_text: str
    issue_url: str
    pr_url: str | None = None


async def run_phone_trigger(
    orchestrator: Orchestrator,
    github: GitHubCli,
    worktrees: GitWorktreeManager,
    intake_text: str,
    *,
    pr_url_resolver: Callable[[OrchestratorRun], str | None] | None = None,
) -> PhoneRunReply:
    """Create a phone-triggered issue and advance its durable run with adapters."""
    normalized = intake_text.strip()
    if not normalized:
        raise ValueError("intake_text must not be empty")
    title = f"Phone request: {normalized[:90]}"
    body = (
        "Created from an authorized Telegram intake.\n\n"
        f"Request:\n{normalized}\n\n"
        "The durable orchestrator owns the isolated worktree, QA gates, and human approval."
    )
    issue_number, issue_url = github.create_issue(title, body, label="phone-triggered")
    run_start = await start_issue_run(
        orchestrator, github, worktrees, title, body, issue_number=issue_number
    )
    state = await orchestrator.run_until_blocked(run_start.run_id)
    pr_url = pr_url_resolver(state) if pr_url_resolver else None
    return PhoneRunReply(state.status, normalized, issue_url, pr_url)


async def start_issue_run(
    orchestrator: Orchestrator,
    github: GitHubCli,
    worktrees: GitWorktreeManager,
    title: str,
    body: str,
    budget: Budget = Budget(),
    issue_number: int | None = None,
) -> RunStart:
    """Create/link an issue, allocate an isolated worktree, and persist the run."""
    if issue_number is None:
        issue_number, issue_url = github.create_issue(title, body)
    else:
        issue_url = github.issue_url(issue_number)
    run_id = uuid4()
    branch_name, worktree_path = worktrees.create(issue_number, run_id)
    await orchestrator.create_run(
        issue_number,
        branch_name,
        str(worktree_path),
        budget,
        run_id=run_id,
    )
    return RunStart(run_id, issue_number, issue_url, branch_name, worktree_path)
