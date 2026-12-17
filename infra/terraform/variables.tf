variable "aws_region" {
  description = "AWS region for QazCord infrastructure"
  type        = string
  default     = "eu-central-1"
}

variable "environment" {
  description = "Deployment environment (dev or prod)"
  type        = string
  default     = "prod"
}

variable "domain_name" {
  description = "Root domain name (e.g. qazcord.site)"
  type        = string
  default     = "qazcord.site"
}

variable "github_repo" {
  description = "GitHub repository allowed to assume OIDC deploy role (owner/repo)"
  type        = string
  default     = "AslanMurzalin/WebFrontFinal_ARSK"
}

variable "db_username" {
  description = "PostgreSQL master username"
  type        = string
  default     = "webfront"
}

variable "alert_email" {
  description = "Email for AWS budget alerts (empty disables the budget)"
  type        = string
  default     = ""
}

variable "monthly_budget_usd" {
  description = "Monthly cost budget in USD"
  type        = string
  default     = "80"
}

variable "ingress_load_balancer_dns_name" {
  description = "DNS name of the existing ingress-nginx load balancer (set after the cluster service is provisioned)"
  type        = string
  default     = ""
}

variable "ingress_load_balancer_zone_id" {
  description = "Hosted zone ID of the existing ingress-nginx load balancer"
  type        = string
  default     = ""
}
