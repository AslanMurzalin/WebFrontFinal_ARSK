# Generated secrets live only in Terraform state (encrypted S3) and AWS Secrets Manager - never in git.
resource "random_password" "db" {
  length  = 32
  special = false
}

resource "random_password" "jwt" {
  length  = 64
  special = false
}

resource "random_password" "livekit" {
  length  = 48
  special = false
}

resource "random_password" "telegram" {
  length  = 48
  special = false
}

resource "random_password" "grafana" {
  length  = 32
  special = false
}

# Application identity for S3 presigned uploads (the app signs URLs with these keys).
resource "aws_iam_user" "app_s3" {
  name = "${local.name_prefix}-app-s3"
}

resource "aws_iam_user_policy" "app_s3" {
  name = "media-bucket-access"
  user = aws_iam_user.app_s3.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:ListBucket",
          "s3:GetBucketLocation",
          "s3:GetBucketCORS",
          "s3:PutBucketCORS",
        ]
        Resource = aws_s3_bucket.media.arn
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = "${aws_s3_bucket.media.arn}/*"
      }
    ]
  })
}

resource "aws_iam_access_key" "app_s3" {
  user = aws_iam_user.app_s3.name
}

resource "aws_secretsmanager_secret" "app" {
  name                    = "${local.name_prefix}/app"
  recovery_window_in_days = 0
}

# Optional third-party credentials are entered directly in Secrets Manager after
# Terraform creates this container. Their values are deliberately not managed
# here or stored in Terraform state.
resource "aws_secretsmanager_secret" "integrations" {
  name                    = "${local.name_prefix}/integrations"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id

  secret_string = jsonencode({
    database_url            = "postgresql+asyncpg://${var.db_username}:${random_password.db.result}@${aws_db_instance.postgres.address}:5432/webfront"
    db_host                 = aws_db_instance.postgres.address
    db_user                 = var.db_username
    db_password             = random_password.db.result
    db_name                 = "webfront"
    redis_url               = "redis://${aws_elasticache_cluster.redis.cache_nodes[0].address}:6379/0"
    jwt_secret              = random_password.jwt.result
    livekit_api_secret      = random_password.livekit.result
    telegram_webhook_secret = random_password.telegram.result
    grafana_password        = random_password.grafana.result
    s3_bucket               = aws_s3_bucket.media.bucket
    s3_region               = var.aws_region
    s3_access_key           = aws_iam_access_key.app_s3.id
    s3_secret_key           = aws_iam_access_key.app_s3.secret
  })
}
