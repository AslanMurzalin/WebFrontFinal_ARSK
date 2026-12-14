terraform {
  required_version = ">= 1.8.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  # Remote state with S3 + DynamoDB locking (configured via -backend-config in CI/deploy)
  backend "s3" {}
}

provider "aws" {
  region = var.aws_region
}
