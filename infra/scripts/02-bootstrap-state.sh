#!/usr/bin/env bash
# Создаёт S3-бакет и DynamoDB-таблицу для remote state Terraform (один раз).
set -euo pipefail
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-eu-central-1}}"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET="qazcord-tfstate-${ACCOUNT}"
TABLE="qazcord-tflock"

if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [ "$REGION" = "us-east-1" ]; then
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION"
  else
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" \
      --create-bucket-configuration "LocationConstraint=$REGION"
  fi
fi
aws s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$BUCKET" \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-public-access-block --bucket "$BUCKET" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

if ! aws dynamodb describe-table --table-name "$TABLE" --region "$REGION" >/dev/null 2>&1; then
  aws dynamodb create-table --table-name "$TABLE" --region "$REGION" \
    --attribute-definitions AttributeName=LockID,AttributeType=S \
    --key-schema AttributeName=LockID,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST >/dev/null
  aws dynamodb wait table-exists --table-name "$TABLE" --region "$REGION"
fi

cat <<MSG

Готово. Дальше:
  cd infra/terraform
  terraform init -backend-config="bucket=$BUCKET" -backend-config="key=qazcord/prod.tfstate" \\
    -backend-config="region=$REGION" -backend-config="dynamodb_table=$TABLE" -backend-config="encrypt=true"
  terraform apply -var="aws_region=$REGION" -var="alert_email=ТВОЙ_EMAIL"
MSG
