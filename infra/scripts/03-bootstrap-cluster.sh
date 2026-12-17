#!/usr/bin/env bash
# Ставит в EKS ingress-nginx, cert-manager, metrics-server, создаёт ClusterIssuer и DNS-записи Route53.
# Запуск (после terraform apply):  bash infra/scripts/03-bootstrap-cluster.sh you@example.com
set -euo pipefail
EMAIL="${1:?usage: 03-bootstrap-cluster.sh <letsencrypt-email>}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TF="$ROOT/infra/terraform"
export PATH="$HOME/bin:$PATH"

REGION=$(terraform -chdir="$TF" output -raw aws_region)
CLUSTER=$(terraform -chdir="$TF" output -raw eks_cluster_name)
ZONE_ID=$(terraform -chdir="$TF" output -raw route53_zone_id)
DOMAIN="${DOMAIN:-qazcord.site}"

aws eks update-kubeconfig --region "$REGION" --name "$CLUSTER"
kubectl get nodes

helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx >/dev/null
helm repo add jetstack https://charts.jetstack.io >/dev/null
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ >/dev/null
helm repo update >/dev/null

helm upgrade --install metrics-server metrics-server/metrics-server -n kube-system
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx -n ingress-nginx --create-namespace \
  -f "$ROOT/infra/k8s/cluster/ingress-nginx-values.yaml" --wait --timeout 10m
helm upgrade --install cert-manager jetstack/cert-manager -n cert-manager --create-namespace \
  --set crds.enabled=true --wait --timeout 10m

sed "s/__LETSENCRYPT_EMAIL__/$EMAIL/" "$ROOT/infra/k8s/cluster/cluster-issuer.yaml" | kubectl apply -f -
kubectl create namespace qazcord-prod --dry-run=client -o yaml | kubectl apply -f -
kubectl create namespace qazcord-dev --dry-run=client -o yaml | kubectl apply -f -

echo "Жду адрес балансировщика ingress-nginx..."
LB=""
for _ in $(seq 1 60); do
  LB=$(kubectl -n ingress-nginx get svc ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || true)
  [ -n "$LB" ] && break
  sleep 10
done
[ -n "$LB" ] || { echo "Балансировщик не получил адрес"; exit 1; }
echo "LB: $LB"

CHANGES=""
for HOST in app api dev api-dev; do
  CHANGES="$CHANGES{\"Action\":\"UPSERT\",\"ResourceRecordSet\":{\"Name\":\"$HOST.$DOMAIN\",\"Type\":\"CNAME\",\"TTL\":60,\"ResourceRecords\":[{\"Value\":\"$LB\"}]}},"
done
aws route53 change-resource-record-sets --hosted-zone-id "$ZONE_ID" \
  --change-batch "{\"Changes\":[${CHANGES%,}]}" >/dev/null

cat <<MSG

Готово. DNS: app/api/dev/api-dev.$DOMAIN -> $LB
Значения для GitHub (Settings -> Secrets and variables -> Actions -> Variables):
  AWS_DEPLOY_ROLE_ARN = $(terraform -chdir="$TF" output -raw github_deploy_role_arn)
  AWS_REGION          = $REGION
  EKS_CLUSTER_NAME    = $CLUSTER
  DOMAIN              = $DOMAIN
  APP_SECRET_NAME     = $(terraform -chdir="$TF" output -raw app_secret_name)
MSG
