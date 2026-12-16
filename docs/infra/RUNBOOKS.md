# Operations runbooks

These are executable checklists; incident outcomes and timings must be filled from real runs.

## API degraded

1. Check `/api/v1/readyz` and `/metrics` (do not treat liveness as a load benchmark).
2. Inspect trace IDs and RED alerts; preserve secrets and message content.
3. Roll back the last deployment only through the approved CI/CD workflow.

Status: **template / needs human** until an operator validates the commands in the target cluster.

## Database unavailable

Check PgBouncer saturation, failover status, and backup freshness. Do not run destructive
SQL during an incident. Attach an incident timeline and command output.

## Redis unavailable

Verify graceful degradation, queue backlog, and WebSocket reconnects. Restore service before
replaying queued jobs; record duplicate/idempotency checks.
