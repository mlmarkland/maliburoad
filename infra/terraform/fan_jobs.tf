# Fan remix jobs — import existing table before first apply:
#   terraform import aws_dynamodb_table.fan_jobs maliburoad-fan-jobs
#
# GSI visitor_id-created_at-index enables O(1) visitor history (PR-6b).
# Online index creation on existing table; historical items with visitor_id=null
# are excluded from history queries.

resource "aws_dynamodb_table" "fan_jobs" {
  name         = "maliburoad-fan-jobs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "fan_job_id"

  attribute {
    name = "fan_job_id"
    type = "S"
  }

  attribute {
    name = "visitor_id"
    type = "S"
  }

  attribute {
    name = "created_at"
    type = "S"
  }

  global_secondary_index {
    name            = "visitor_id-created_at-index"
    hash_key        = "visitor_id"
    range_key       = "created_at"
    projection_type = "ALL"
  }

  lifecycle {
    prevent_destroy = true
  }
}

output "fan_jobs_table" {
  value = aws_dynamodb_table.fan_jobs.name
}

output "fan_jobs_visitor_gsi" {
  value = "visitor_id-created_at-index"
}