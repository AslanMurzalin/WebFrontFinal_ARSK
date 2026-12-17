# Observability runbook

## What is committed

- `infra/k8s/observability/` deploys the pinned `grafana/otel-lgtm:0.11.0` image in namespace `observability`.
- The image currently starts as root, so the pod-level `runAsNonRoot` requirement is explicitly disabled to avoid `CreateContainerConfigError`. `allowPrivilegeEscalation: false` remains enabled at the container level. This is a least-change compatibility trade-off, not a claim that the image is non-root hardened; replace or rebuild the image with a verified non-root user before tightening this setting.
- The Grafana/OTLP Service exposes ports 3000, 4317 (OTLP/gRPC), and 4318 (OTLP/HTTP).
- The pod uses `emptyDir` for `/data`, not a PVC. This keeps the manifest self-contained but means LGTM data is lost when the pod is replaced; use a PVC before treating this as production-retention storage.
- Grafana dashboards and alert rules are provisioned from ConfigMaps. The RED panels use the API `/metrics` counters; USE panels cover collector CPU and memory.
- `infra/k8s/cluster/ingress-nginx-values.yaml` enables ingress-nginx OpenTelemetry export to `otel-lgtm.observability.svc.cluster.local:4317`.
- The deploy workflow reads `grafana_password` from the Terraform-managed AWS Secrets Manager application secret, creates the short-lived Kubernetes basic-auth/admin secret, and never writes the password to git.
- Terraform creates `obs.<domain>` as an alias record only when `ingress_load_balancer_dns_name` and `ingress_load_balancer_zone_id` are supplied for the existing ingress-nginx load balancer.

## Backend telemetry

Set `OTEL_EXPORTER_OTLP_ENDPOINT` to the in-cluster OTLP/HTTP endpoint (the deploy workflow uses `http://otel-lgtm.observability.svc.cluster.local:4318`). The application configures FastAPI, SQLAlchemy, Redis, and httpx instrumentation when this value is non-empty. SQLAlchemy is attached to the existing async database engine's `engine.sync_engine`, so database query spans are emitted in addition to connection spans. The regression test executes a bound query and verifies that the query span is present without exporting the bound value. `TraceContextMiddleware` preserves W3C trace IDs, returns `X-Trace-Id`, and emits JSON logs containing `trace_id` and an optional `user_id`; token/password-like values are redacted.

## Deployment checks

These repository checks were run for this change:

- `uv run pytest -q` — 53 passed.
- `uvx bandit -r src/webfront -ll` — no issues identified.
- `uvx openapi-spec-validator docs/specs/openapi.yaml` — OK.
- `kubectl kustomize infra/k8s/observability` and the dev overlay — rendered successfully.
- Frontend `npm ci`, `npm run lint`, `npm test`, `npm run openapi:check`, and `npm run build` — completed; lint/build retain the existing `ChatStage.tsx` `<img>` warning.

Terraform CLI was not installed in this workstation, and the local Alembic commands could not reach the configured PostgreSQL endpoint. The GitHub CI run must provide the authoritative Terraform fmt/plan, migration, Docker/Trivy, and gitleaks results.

## Human cluster verification (not run here)

After deployment, an operator must verify:

1. `kubectl -n observability get deploy,svc,ingress,pods` and pod readiness.
2. `kubectl -n observability logs deploy/otel-lgtm` for collector/Grafana startup errors.
3. `dig +short obs.<domain>` resolves to the ingress load balancer and `curl -I http://obs.<domain>` redirects to HTTPS.
4. `curl -u admin:<password> https://obs.<domain>/api/health` returns Grafana health.
5. A request to the API carries `X-Trace-Id`; the same trace is visible in Grafana/Tempo and in a JSON API log line.
6. The RED panels have data, USE panels are populated, and both provisioned alert rules evaluate as expected.

No live cluster, DNS, TLS, dashboard-data, Tempo query-span, or alert-firing result is claimed by this change; Docker and a live cluster were not available for local verification.
