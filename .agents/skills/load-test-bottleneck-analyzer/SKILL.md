---
name: load-test-bottleneck-analyzer
description: >
  Analyze k6 JSON load-test summaries and DB/OTel metrics exports to produce a
  ranked bottleneck list (N+1 queries, missing indexes, pool exhaustion, uncached
  reads) with QazCord-specific fixes. Trigger whenever reviewing load-test runs
  across the 1K-100K user tiers, debugging p95/p99 latency spikes, or updating
  docs/load-testing/REPORT.md.
---

# QazCord Load-Test Bottleneck Analyzer

Turn raw k6 JSON outputs and DB/OTel telemetry into a prioritized bottleneck report for QazCord's progressive load tiers (`1K -> 5K -> 10K -> 25K -> 50K -> 75K -> 100K`).

## Step-by-Step Workflow

1. **Verify test scope**: Confirm the k6 run exercises real product endpoints (`/api/v1/guilds`, `/api/v1/channels/{id}/messages`, `/api/v1/ws`) and does **not** benchmark `GET /api/v1/healthz` (prohibited by `AGENTS.md` Section 6).
2. **Parse the k6 JSON summary** (and optional DB/OTel metrics JSON):
   ```bash
   uv run python .agents/skills/load-test-bottleneck-analyzer/bin/analyze-k6-bottlenecks.py <k6-summary.json> --otel <otel-metrics.json>
   ```
   If no k6 summary exists yet, run static bottleneck readiness against `src/webfront/` and `alembic/`:
   ```bash
   uv run python .agents/skills/load-test-bottleneck-analyzer/bin/analyze-k6-bottlenecks.py --scan-repo
   ```
3. **Classify and rank findings** across the 4 primary bottleneck classes:
   - **Pool exhaustion**: high DB wait time / `QueuePool` timeouts / `503` spikes under high VUs -> tune SQLAlchemy `pool_size`/`max_overflow`, enable PgBouncer transaction pooling, and keep external I/O outside DB transactions.
   - **Missing indexes**: sequential scans or slow `SELECT` spans on `messages(channel_id, seq)`, `guild_members(guild_id, user_id)`, or `refresh_tokens(token_hash)` -> add composite Alembic indexes.
   - **N+1 queries**: `db_queries_per_request > 5` on list endpoints (`GET /guilds`, `GET /channels/{id}/messages`) -> replace lazy loops with `selectinload()` / `joinedload()` or batched `IN` queries.
   - **Uncached reads**: repeated hot reads (`GET /guilds/{id}/channels`, membership checks, user profiles) hitting Postgres on every request -> add short-TTL Redis read-through caching invalidated on mutation.
4. **Apply one bottleneck fix at a time**, re-run the same k6 tier, and log before/after p95, RPS, and error rate in `docs/load-testing/REPORT.md`.

## Checklist

- [ ] Run does not benchmark `GET /api/v1/healthz`.
- [ ] k6 JSON summary (`http_req_duration`, `http_req_failed`, `http_reqs`, `vus_max`) parsed cleanly.
- [ ] DB/OTel metrics checked for pool saturation, slow SQL spans, and query-per-request fan-out.
- [ ] Ranked bottlenecks include concrete file/table targets and measurable acceptance thresholds.
- [ ] Before/after evidence recorded in `docs/load-testing/REPORT.md`.
