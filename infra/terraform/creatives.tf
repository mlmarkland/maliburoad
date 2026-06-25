# Creative plane storage — formalized alongside deploy-aws.ps1 (Phase 0/1)
# Apply when maliburoad-terraform-state bucket exists.

data "aws_caller_identity" "current" {}

locals {
  creatives_source_bucket  = "maliburoad-creatives-source-${data.aws_caller_identity.current.account_id}"
  creatives_derived_bucket = "maliburoad-creatives-derived-${data.aws_caller_identity.current.account_id}"
  harness_lambda_role_arn  = "arn:aws:iam::725652782233:role/makato-harness-lambda"
}

data "aws_iam_policy_document" "creatives_source_harness_read" {
  statement {
    sid    = "HarnessFractalizerCorpusRead"
    effect = "Allow"
    principals {
      type        = "AWS"
      identifiers = [local.harness_lambda_role_arn]
    }
    actions = ["s3:GetObject"]
    resources = [
      "${aws_s3_bucket.creatives_source.arn}/fan/*",
    ]
  }
}

resource "aws_s3_bucket_policy" "creatives_source_harness_read" {
  bucket = aws_s3_bucket.creatives_source.id
  policy = data.aws_iam_policy_document.creatives_source_harness_read.json
}

resource "aws_s3_bucket" "creatives_source" {
  bucket = local.creatives_source_bucket
}

resource "aws_s3_bucket" "creatives_derived" {
  bucket = local.creatives_derived_bucket
}

resource "aws_s3_bucket_public_access_block" "creatives_source" {
  bucket = aws_s3_bucket.creatives_source.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_public_access_block" "creatives_derived" {
  bucket = aws_s3_bucket.creatives_derived.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_dynamodb_table" "creative_jobs" {
  name         = "maliburoad-creative-jobs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "job_id"

  attribute {
    name = "job_id"
    type = "S"
  }
}

output "creatives_source_bucket" {
  value = aws_s3_bucket.creatives_source.bucket
}

output "creatives_derived_bucket" {
  value = aws_s3_bucket.creatives_derived.bucket
}

output "creative_jobs_table" {
  value = aws_dynamodb_table.creative_jobs.name
}