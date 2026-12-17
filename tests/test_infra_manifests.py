from pathlib import Path

import yaml


def _load(path: str) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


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


def test_terraform_plan_workflow_requires_remote_state_lock() -> None:
    workflow = Path(".github/workflows/terraform-plan.yml").read_text(encoding="utf-8")
    assert "terraform init" in workflow
    assert 'dynamodb_table=qazcord-tflock' in workflow
    assert "terraform plan" in workflow
    assert "-lock=false" not in workflow
    assert "-lock-timeout=5m" in workflow
    assert "set -o pipefail" in workflow


def test_terraform_plan_role_can_acquire_remote_state_lock() -> None:
    iam = Path("infra/terraform/iam.tf").read_text(encoding="utf-8")
    assert 'Sid    = "TerraformStateLock"' in iam
    for action in ("dynamodb:DescribeTable", "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DeleteItem"):
        assert action in iam
    assert 'table/qazcord-tflock"' in iam
