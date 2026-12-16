# Progressive load-testing report (issue #78)

## Harness

`load-tests/qazcord.js` is intended to be a configurable k6 protocol + `k6/browser`
suite. It accepts `TIER`, `RAMP_UP`, `HOLD`, `BROWSER_VUS`,
`THINK_TIME_SECONDS`, `AUTH_TOKEN`, `BASE_URL`, and `BROWSER_BASE_URL`. Personas
are represented by weighted flow tags (`guild-list`, `channel-list`,
`message-write`, `websocket`) and metered integrations remain behind the mock
environment.

The script does not benchmark a liveness endpoint. **Harness issue found:** it
requests `/api/v1/users/me/channels`, which is not an implemented route; the API
provides `/api/v1/users/me` instead. As written, this yields 404 and prevents the
authenticated message-write flow from selecting a channel. Fix the flow to read
guilds, then `/api/v1/guilds/{guild_id}/channels`, before treating the k6 suite as
covering channel/message traffic.

## Local synthetic backend run (2026-12-17)

To avoid putting load on the temporary Render preview, the FastAPI application was
called in-process through HTTPX `ASGITransport`. The run used a fresh SQLite file
under the OS temporary directory and created one disposable test user/guild/channel.
It did not use or modify the project database. No Render requests were part of this
run.

Each virtual user repeatedly issued authenticated, read-only requests to:

- `GET /api/v1/guilds`
- `GET /api/v1/guilds/{guild_id}/channels`
- `GET /api/v1/channels/{channel_id}/messages`

Each stage lasted 5 seconds and had no think time. The measurements are useful as
a local application-code smoke/load check only; they exclude Uvicorn, sockets,
PostgreSQL, Redis, browser rendering, WebSockets, and external providers.

| Concurrent users | Duration | Requests | Throughput | p50 | p95 | p99 | Errors |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 5.02 s | 450 | 89.59 req/s | 10.96 ms | 13.78 ms | 14.82 ms | 0 |
| 5 | 5.05 s | 513 | 101.55 req/s | 47.36 ms | 75.10 ms | 89.89 ms | 0 |
| 10 | 5.16 s | 600 | 116.31 req/s | 85.40 ms | 118.36 ms | 144.25 ms | 0 |

All responses were HTTP 200. Latency rises with concurrency in this synthetic
single-process run, but these figures must not be presented as deployed capacity
or as PostgreSQL/Redis performance. The seven required external tiers below remain
not run.

The static bottleneck audit also flagged two items for profiling before tuning:
SQLAlchemy uses default pool sizing in `src/webfront/db.py`, and the message list
path may issue N+1 queries in `src/webfront/messages.py`. No PostgreSQL/OTel
measurements were available to confirm either finding.

## Required tiers

| Tier | Result | Evidence |
|---:|---|---|
| 1,000 | not run | Needs a provisioned environment and human-run k6 command |
| 5,000 | not run | Needs a provisioned environment and human-run k6 command |
| 10,000 | not run | Needs a provisioned environment and human-run k6 command |
| 25,000 | not run | Needs a provisioned environment and human-run k6 command |
| 50,000 | not run | Needs a provisioned environment and human-run k6 command |
| 75,000 | not run | Needs a provisioned environment and human-run k6 command |
| 100,000 | not run | Needs a provisioned environment and human-run k6 command |

Example (human-only): `k6 run -e TIER=10000 -e BASE_URL=https://api.qazcord.kz load-tests/qazcord.js`.

## Bottleneck & Tuning Log

No measurements are claimed. After each real run, export k6 JSON and OTel/DB
metrics, then run `.agents/skills/load-test-bottleneck-analyzer/bin/analyze-k6-bottlenecks.py`.
Record exact p95/p99, pool saturation, query counts, fixes, and before/after graphs
here. OTel screenshots are **not run / needs human** until the environment exists.

Status: **partial**; the harness and reproducible templates are implemented, but
all seven external load tiers remain `not run` in this environment.

This is the final implementation snapshot for issue #78; measured performance
numbers must be appended only from a real run.
