# Observability runbook (issue #77)

The API now propagates W3C `traceparent` IDs (or generates one), returns `X-Trace-ID`,
and exposes RED counters at `/metrics`. `JsonLogFormatter` emits timestamp, level,
service, trace ID, and nullable user ID only; request bodies, credentials, and message
content are deliberately excluded.

`infra/observability/grafana-dashboard.json` and `slo-alerts.yaml` are importable IaC
templates. SQLAlchemy/Redis exporter wiring and a live collector require deployment
configuration and are **partial / needs human**; no live traces, dashboards, or SLO
measurements are claimed here.

Status: **partial** until a collector, SQLAlchemy/Redis exporters, and production
dashboards are deployed and measured by a human operator.
