# Malibu Road infrastructure — maliburoad-* only, isolated from RINX
# Phase 0: deploy-aws.ps1 provisions resources; Terraform formalizes in Phase 1

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
  backend "s3" {
    bucket = "maliburoad-terraform-state"
    key    = "maliburoad/phase0/terraform.tfstate"
    region = "us-east-1"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project = "maliburoad"
    }
  }
}

variable "aws_region" {
  default = "us-east-1"
}

variable "canonical_domain" {
  default = "montgomerymarkland.com"
}

# Resources created by deploy-aws.ps1 in Phase 0/PR-1:
# - maliburoad-events (DynamoDB)
# - maliburoad-creative-jobs (DynamoDB) — see creatives.tf
# - maliburoad-hub-static-{account} (S3)
# - maliburoad-creatives-source-{account} (S3) — see creatives.tf
# - maliburoad-creatives-derived-{account} (S3) — see creatives.tf
# - maliburoad-api (Lambda)
# - maliburoad-http-api (API Gateway)
# - maliburoad-lambda-role (IAM)

output "canonical_domain" {
  value = var.canonical_domain
}