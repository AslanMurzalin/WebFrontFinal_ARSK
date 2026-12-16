from pathlib import Path

import yaml


def _load(path: str) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def test_ingress_covers_kz_hosts_and_security_controls() -> None:
    ingress = _load("infra/k8s/base/ingress.yaml")
    annotations = ingress["metadata"]["annotations"]
    assert annotations["cert-manager.io/cluster-issuer"] == "letsencrypt-prod"
    assert annotations["nginx.ingress.kubernetes.io/ssl-protocols"] == "TLSv1.2 TLSv1.3"
    assert annotations["nginx.ingress.kubernetes.io/proxy-body-size"] == "12m"
    assert annotations["nginx.ingress.kubernetes.io/limit-rps"] == "60"
    assert annotations["nginx.ingress.kubernetes.io/limit-connections"] == "50"
    assert {host for item in ingress["spec"]["tls"] for host in item["hosts"]} == {
        "app.qazcord.kz", "api.qazcord.kz", "dev.qazcord.kz", "obs.qazcord.kz"
    }
    assert {rule["host"] for rule in ingress["spec"]["rules"]} == {
        "app.qazcord.kz", "api.qazcord.kz", "dev.qazcord.kz", "obs.qazcord.kz"
    }


def test_cluster_issuer_uses_acme_without_committed_keys() -> None:
    issuer = _load("infra/k8s/base/cluster-issuer.yaml")
    assert issuer["spec"]["acme"]["server"].startswith("https://acme")
    assert "privateKeySecretRef" in issuer["spec"]["acme"]
    assert "tls.key" not in Path("infra/k8s/base/cluster-issuer.yaml").read_text()
