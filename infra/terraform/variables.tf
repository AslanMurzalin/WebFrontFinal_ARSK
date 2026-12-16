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
