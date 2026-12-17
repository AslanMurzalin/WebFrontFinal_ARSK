# Progressive load-testing report (issue #78)

## Harness

`load-tests/qazcord.js` is a configurable k6 protocol + `k6/browser` suite. It
accepts `TIER=1K|5K|10K|25K|50K|75K|100K` (numeric values remain accepted),
`RAMP_UP`, `HOLD`, `BROWSER_VUS`, `THINK_TIME_SECONDS`,
`AUTH_TOKEN`, `BASE_URL`, and `BROWSER_BASE_URL`. Personas are represented by
weighted flow tags (`guild-list`, `channel-list`, `message-write`, `websocket`)
and metered integrations remain behind the mock environment.

The script exercises guild/channel reads, authenticated message writes, WebSocket
connectivity, and a browser page interaction. It does not benchmark a liveness
endpoint.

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

Example (human-only): `k6 run -e TIER=10K -e BASE_URL=https://api.qazcord.site load-tests/qazcord.js`.

## Bottleneck & Tuning Log

No measurements are claimed. After each real run, export k6 JSON and OTel/DB
metrics, then run `.agents/skills/load-test-bottleneck-analyzer/bin/analyze-k6-bottlenecks.py`.
Record exact p95/p99, pool saturation, query counts, fixes, and before/after graphs
here. OTel screenshots are **not run / needs human** until the environment exists.

Status: **partial**; the harness and reproducible templates are implemented, but
all seven external load tiers remain `not run` in this environment.

This is the final implementation snapshot for issue #78; measured performance
numbers must be appended only from a real run.
