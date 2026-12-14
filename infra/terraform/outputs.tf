output "eks_cluster_name" {
  value = aws_eks_cluster.main.name
}

output "rds_endpoint" {
  value = aws_db_instance.postgres.endpoint
}

output "redis_endpoint" {
  value = aws_elasticache_cluster.redis.cache_nodes[0].address
}

output "ecr_backend_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "ecr_frontend_url" {
  value = aws_ecr_repository.frontend.repository_url
}

output "media_bucket_name" {
  value = aws_s3_bucket.media.bucket
}

output "route53_zone_id" {
  value = aws_route53_zone.primary.zone_id
}

output "github_deploy_role_arn" {
  value = aws_iam_role.github_deploy.arn
}
