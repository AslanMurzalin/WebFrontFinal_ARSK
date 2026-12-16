# .kz Ingress/TLS runbook (issue #79)

The base Kustomize ingress provisions the `app.qazcord.kz`, `api.qazcord.kz`,
`dev.qazcord.kz`, and `obs.qazcord.kz` hosts through cert-manager's
`letsencrypt-prod` ClusterIssuer. NGINX enforces HTTP→HTTPS redirects, TLS 1.2/1.3,
HSTS, security headers, 12 MiB body caps, per-IP request/connection limits, and
long WebSocket proxy timeouts.

## Human-only steps

1. Replace `platform@example.kz` with an owned mailbox and apply the manifests in a
   cluster with NGINX Ingress and cert-manager installed.
2. Point the four DNS records at the ingress load balancer and verify ACME issuance.
3. Run SSL Labs against `api.qazcord.kz`; save the real A/A+ screenshot as
   `docs/infra/tls-proof.png`. This repository intentionally does not fabricate that
   external proof, so the criterion remains `needs human` until performed.

Validation that does not require a cluster: `kubectl kustomize infra/k8s/overlays/dev`
and `kubectl kustomize infra/k8s/overlays/prod`.

Status: **partial** until a human performs DNS/ACME provisioning and attaches the
real SSL Labs screenshot; no external result is claimed here.
