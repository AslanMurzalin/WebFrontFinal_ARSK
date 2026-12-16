terraform {
  required_version = ">= 1.8.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Remote state with S3 + DynamoDB locking (configured via -backend-config, see infra/scripts/bootstrap-state.sh)
  backend "s3" {}
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "qazcord"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
