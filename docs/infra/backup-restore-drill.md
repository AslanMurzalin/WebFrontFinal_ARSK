# Backup and restore drill

Status: **not run / needs human**. No backup, RPO, RTO, or restore success is claimed.

## Procedure

1. Confirm the latest encrypted PostgreSQL backup and retention policy.
2. Restore into an isolated namespace/database; never overwrite production.
3. Run Alembic checks and application smoke tests against the restored copy.
4. Record start/end timestamps, row counts, checksum comparison, RPO, and RTO.
5. Destroy the isolated copy according to the approved retention policy.

| Drill date | Backup ID | RPO | RTO | Verification | Operator |
|---|---|---:|---:|---|---|
| — | — | — | — | not run | — |
