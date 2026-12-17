from pathlib import Path
import json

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
    security_headers = annotations["nginx.ingress.kubernetes.io/configuration-snippet"]
    assert 'Permissions-Policy: geolocation=(), microphone=(self), camera=()' in security_headers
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
    assert container["resources"]["limits"]["memory"] == "4Gi"
    assert container["resources"]["requests"]["memory"] == "1Gi"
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


def test_lgtm_uses_image_native_grafana_provisioning_paths_and_uids() -> None:
    stack = _load_all("infra/k8s/observability/lgtm.yaml")[0]
    container = stack["spec"]["template"]["spec"]["containers"][0]
    mounts = {mount["name"]: mount["mountPath"] for mount in container["volumeMounts"]}
    assert mounts["dashboard-provider"] == "/otel-lgtm/grafana/conf/provisioning/dashboards/qazcord.yaml"
    assert mounts["alerting"] == "/otel-lgtm/grafana/conf/provisioning/alerting/qazcord.yaml"
    assert mounts["dashboards"] == "/otel-lgtm/grafana/dashboards/qazcord-red-use.json"
    dashboard = json.loads(Path("infra/observability/grafana-dashboard.json").read_text(encoding="utf-8"))
    datasource_uids = {
        target["datasource"]["uid"]
        for panel in dashboard["panels"]
        for target in panel["targets"]
    }
    assert {"prometheus", "loki"} <= datasource_uids

    alerting = Path("infra/k8s/observability/alerting-configmap.yaml").read_text(encoding="utf-8")
    assert "qazcord_http_server_errors_total" in alerting
    assert "qazcord_process_memory_bytes" in alerting
    assert "webfront_http_" not in alerting


def test_otel_configuration_has_no_static_credentials() -> None:
    workflow = Path(".github/workflows/deploy.yml").read_text(encoding="utf-8")
    values = Path("infra/k8s/cluster/ingress-nginx-values.yaml").read_text(encoding="utf-8")
    secrets = Path("infra/terraform/secrets.tf").read_text(encoding="utf-8")
    assert "grafana_password" in secrets
    assert "GRAFANA_PASSWORD=$(j grafana_password)" in workflow
    assert "enable-opentelemetry: \"true\"" in values
    assert "password: qazcord" not in workflow.lower()
