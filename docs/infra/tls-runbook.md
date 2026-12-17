# TLS runbook (issue #110)

The base Kustomize ingress provisions the `app.qazcord.site` and `api.qazcord.site`
hosts through cert-manager's `letsencrypt-prod` ClusterIssuer. NGINX enforces
HTTP→HTTPS redirects, TLS 1.2/1.3, HSTS, security headers, 12 MiB body caps,
per-IP request/connection limits, and long WebSocket proxy timeouts.

## Observed external proof

The supplied [SSL Labs screenshot](tls-proof.png) shows:

- Host: `api.qazcord.site`.
- Assessment timestamp: **17 Dec 2026 01:01:48 UTC**.
- Grade: **A+** (shown for both scanned servers).

This records the screenshot exactly as supplied; it is not a claim that a new
scan was run by this change.

## Reproducible HTTP checks

Run these checks against the live deployment after DNS and ingress are available:

```bash
# HTTP must redirect to HTTPS; inspect the status and Location header.
curl -sS -I http://api.qazcord.site

# HTTPS must return Strict-Transport-Security.
curl -sS -I https://api.qazcord.site
```

Expected evidence is a 301/308 response for the HTTP request with a
`Location: https://api.qazcord.site/...` header, and a
`Strict-Transport-Security` header in the HTTPS response. These curl checks were
not run in this workspace; a human must run them against the live domain.

## Human-only steps

1. Replace `platform@example.kz` with an owned mailbox and apply the manifests in a
   cluster with NGINX Ingress and cert-manager installed.
2. Point the two DNS records at the ingress load balancer and verify ACME issuance.
3. Re-run SSL Labs against `api.qazcord.site` when the deployment changes and
   replace `docs/infra/tls-proof.png` with the dated result.

Validation that does not require a cluster: `kubectl kustomize infra/k8s/overlays/dev`
and `kubectl kustomize infra/k8s/overlays/prod`.

Status: **partial**: the supplied screenshot records an A+ result, but the curl
checks and any future live re-scan still require a human. No TLS remediation
commit is required because the observed grade is not below A.
