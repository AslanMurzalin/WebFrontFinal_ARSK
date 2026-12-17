from pathlib import Path

import yaml


def _load(path: str) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _load_all(path: str) -> list[dict]:
    return list(yaml.safe_load_all(Path(path).read_text(encoding="utf-8")))


def test_ingress_covers_site_hosts_and_security_controls() -> None:
    ingress = _load("infra/k8s/base/ingress.yaml")
    annotations = ingress["metadata"]["annotations"]
    assert annotations["cert-manager.io/cluster-issuer"] == "letsencrypt-prod"
    assert annotations["nginx.ingress.kubernetes.io/ssl-protocols"] == "TLSv1.2 TLSv1.3"
    assert annotations["nginx.ingress.kubernetes.io/proxy-body-size"] == "12m"
    assert annotations["nginx.ingress.kubernetes.io/limit-rps"] == "60"
    assert annotations["nginx.ingress.kubernetes.io/limit-connections"] == "50"
    assert {host for item in ingress["spec"]["tls"] for host in item["hosts"]} == {
        "app.qazcord.site", "api.qazcord.site"
    }
    assert {rule["host"] for rule in ingress["spec"]["rules"]} == {
        "app.qazcord.site", "api.qazcord.site"
    }


def test_cluster_issuer_uses_acme_without_committed_keys() -> None:
    issuer_path = Path("infra/k8s/cluster/cluster-issuer.yaml")
    issuer = _load(str(issuer_path))
    assert issuer["spec"]["acme"]["server"].startswith("https://acme")
    assert "privateKeySecretRef" in issuer["spec"]["acme"]
    assert "tls.key" not in issuer_path.read_text()


def test_observability_stack_is_pinned_and_probes_internal_otlp() -> None:
    documents = _load_all("infra/k8s/observability/lgtm.yaml")
    stack = documents[0]
    container = stack["spec"]["template"]["spec"]["containers"][0]
    assert container["image"] == "grafana/otel-lgtm:0.11.0"
    assert stack["spec"]["template"]["spec"]["securityContext"]["runAsNonRoot"] is False
    assert container["securityContext"]["allowPrivilegeEscalation"] is False
    assert container["resources"]["limits"]["memory"] == "2Gi"
    assert container["readinessProbe"]["httpGet"]["path"] == "/api/health"
    assert {port["containerPort"] for port in container["ports"]} >= {3000, 4317, 4318}
    assert any(volume.get("emptyDir") == {} for volume in stack["spec"]["template"]["spec"]["volumes"])


def test_observability_ingress_requires_tls_and_basic_auth() -> None:
    ingress = _load("infra/k8s/observability/ingress.yaml")
    annotations = ingress["metadata"]["annotations"]
    assert annotations["cert-manager.io/cluster-issuer"] == "letsencrypt-prod"
    assert annotations["nginx.ingress.kubernetes.io/auth-type"] == "basic"
    assert ingress["spec"]["tls"][0]["secretName"] == "observability-tls"
    assert ingress["spec"]["rules"][0]["host"] == "obs.__DOMAIN__"


def test_otel_configuration_has_no_static_credentials() -> None:
    workflow = Path(".github/workflows/deploy.yml").read_text(encoding="utf-8")
    values = Path("infra/k8s/cluster/ingress-nginx-values.yaml").read_text(encoding="utf-8")
    secrets = Path("infra/terraform/secrets.tf").read_text(encoding="utf-8")
    assert "grafana_password" in secrets
    assert "GRAFANA_PASSWORD=$(j grafana_password)" in workflow
    assert "enable-opentelemetry: \"true\"" in values
    assert "password: qazcord" not in workflow.lower()
