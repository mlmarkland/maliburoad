# HITL placement bundles — formalized alongside deploy-aws.ps1

resource "aws_dynamodb_table" "placement_bundles" {
  name         = "maliburoad-placement-bundles"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "bundle_id"

  attribute {
    name = "bundle_id"
    type = "S"
  }
}

output "placement_bundles_table" {
  value = aws_dynamodb_table.placement_bundles.name
}