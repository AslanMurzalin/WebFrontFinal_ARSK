# Unit economics

Status: **partial / needs human**. This is a transparent planning model, not a
claim about QazCord revenue or production spend. Checked 17 December 2026.

| Scale | Cost per active user / month | Total monthly service-cost model | ARPU | Gross margin | CAC payback |
|---:|---:|---:|---:|---:|---:|
| 1,000 active users | not calculable — no measured production usage | not measured | assumption only (no revenue) | not calculable | not calculable |
| 10,000 active users | not calculable — no measured production usage | not measured | assumption only (no revenue) | not calculable | not calculable |
| 100,000 active users | not calculable — no measured production usage | not measured | assumption only (no revenue) | not calculable | not calculable |

## Inputs and assumptions

- QazCord uses AWS-managed PostgreSQL/Redis and S3-compatible object storage in
  the deployment configuration. The repository contains no invoice export,
  production traffic sample, or confirmed paid customer, so a per-user cost
  cannot be derived without inventing utilization.
- LiveKit Cloud is usage-metered by resource consumption (session time and data
  transfer); the official billing page does not provide a universal flat per-user
  rate. A workspace invoice and observed minutes/GB are required for a real
  calculation.
- S3 pricing is usage-based: storage, requests, retrieval, and transfer are
  separate line items. The official page states there is no minimum charge; the
  bucket size, request counts, and egress for each tier are not measured here.
- RDS PostgreSQL pricing depends on region, instance class, deployment mode,
  storage, backups, I/O, and transfer. AWS directs users to the Pricing
  Calculator; no applied AWS bill is claimed here.
- ElastiCache pricing is node/serverless and region dependent. AWS documents
  Redis OSS backup storage at `$0.085/GiB-month` and Valkey Serverless starting
  at `$6/month`; these are published reference points, not QazCord's incurred
  bill.
- ARPU is deliberately an assumption placeholder, not observed revenue. CAC,
  paid conversion, retention, and gross profit per customer are not measured.

## Formulas

`cost per active user = measured monthly service costs / active users`

`gross margin = (revenue - variable costs) / revenue`

`CAC payback months = CAC / monthly gross profit per customer`

## Sources

Prices and billing rules were checked 17 December 2026:

- [LiveKit Cloud billing](https://docs.livekit.io/deploy/admin/billing/) — resource-metered WebRTC time and data transfer.
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/) — storage, request, retrieval, and transfer components; no minimum charge.
- [Amazon RDS for PostgreSQL pricing](https://aws.amazon.com/rds/postgresql/pricing/) — region/instance/storage/backup/transfer components and Pricing Calculator guidance.
- [Amazon ElastiCache pricing](https://aws.amazon.com/elasticache/pricing/) — Redis OSS backup rate and Valkey pricing notes.

Human follow-up: export the AWS and LiveKit invoices, record active-user and
traffic counters for a representative month, choose a documented ARPU hypothesis,
and recompute all three tiers. Until then, all totals remain **not measured**.
