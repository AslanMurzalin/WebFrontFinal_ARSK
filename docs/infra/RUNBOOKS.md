# QazCord operations runbooks

These are executable checklists for the FastAPI/Next.js deployment on EKS.
Incident outcomes, timings, and customer impact must be filled from real runs;
the repository does not claim that these drills were executed.

## 1. API degraded or elevated 5xx

```bash
kubectl -n qazcord-prod get deploy,pods
kubectl -n qazcord-prod get pods -l app=backend
kubectl -n qazcord-prod logs deploy/backend --since=15m --tail=200
curl -fsS https://api.<domain>/api/v1/readyz
curl -fsS https://api.<domain>/metrics
```

Check RED alerts and a trace ID from a failed response. Compare the current image tag with the last known good deployment. Roll back only through the approved deployment workflow; do not edit a live Deployment by hand.

Status: **template / needs human** until validated in the target cluster.

## 2. Database unavailable or pool exhausted

```bash
kubectl -n qazcord-prod describe pod -l app=backend
kubectl -n qazcord-prod logs deploy/backend --since=15m | grep -Ei 'database|pool|timeout'
kubectl -n qazcord-prod get secret qazcord-app -o name
aws rds describe-db-instances --region "$AWS_REGION" --query 'DBInstances[].{id:DBInstanceIdentifier,status:DBInstanceStatus}'
```

Check RDS status, connection-pool saturation, migration-job state, and backup freshness. Do not print secret values or run destructive SQL during an incident. Use the backup/restore drill for recovery, not an ad-hoc production restore.

Status: **template / needs human**.

## 3. Redis unavailable or WebSocket reconnect storm

```bash
kubectl -n qazcord-prod get pods -l app=backend
kubectl -n qazcord-prod logs deploy/backend --since=15m | grep -Ei 'redis|websocket|reconnect'
kubectl -n qazcord-prod get events --sort-by=.lastTimestamp | tail -n 30
```

Verify graceful degradation, queue/backlog behavior, and reconnect rates in OTel. Restore Redis before replaying queued jobs and verify client-nonce idempotency so retries cannot duplicate messages.

Status: **template / needs human**.

## 4. Ingress, TLS, DNS, or WebSocket failure

```bash
kubectl -n ingress-nginx get pods,svc
kubectl -n qazcord-prod get ingress
kubectl -n ingress-nginx logs deploy/ingress-nginx-controller --since=15m --tail=200
curl -sSI http://api.<domain>
curl -sSI https://api.<domain>
dig +short api.<domain>
```

Confirm HTTP-to-HTTPS redirect, HSTS, certificate readiness, body-size/rate limits, and WebSocket upgrade behavior. Do not claim a DNS or SSL result until command output is captured in an evidence issue.

Status: **template / needs human**.

## 5. LGTM/OTel observability unavailable

```bash
kubectl -n observability get deploy,svc,pods
kubectl -n observability logs deploy/otel-lgtm --since=15m --tail=200
kubectl -n observability describe pod -l app=otel-lgtm
kubectl -n observability get ingress
```

Check OTLP receiver readiness, Grafana provisioning mounts, Prometheus metric names, Loki labels, and Tempo query spans. API availability must not depend on Grafana rollout; preserve application logs and traces while the observability stack recovers.

Status: **template / needs human**.

## Change and evidence rules

- Use the deployment workflow for rollback and promotion; never push directly to `main` or paste credentials into a terminal transcript.
- Attach command output, timestamps, trace IDs, and the related issue/PR to an incident record. Mark unavailable checks `not run`.
- Run `gitleaks` before committing any incident artifact and redact tokens, passwords, user content, and private URLs.
