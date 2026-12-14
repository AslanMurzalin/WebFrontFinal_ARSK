variable "aws_region" {
  description = "AWS region for QazCord infrastructure"
  type        = string
  default     = "eu-central-1"
}

variable "environment" {
  description = "Deployment environment (dev or prod)"
  type        = string
  default     = "dev"
}

variable "domain_name" {
  description = "Root .kz domain name (e.g. qazcord.kz)"
  type        = string
  default     = "qazcord.example.kz"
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
