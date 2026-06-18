# Deploy Malibu Road stack to green member account (Phase 2b).
# Wraps deploy-aws.ps1 after assuming OrganizationAccountAccessRole.
param(
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$GreenAccount = "371397508650"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$RoleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"

if ($Profile) { $env:AWS_PROFILE = $Profile }

Write-Host "Assuming $RoleArn for green deploy..."
$creds = aws sts assume-role --role-arn $RoleArn --role-session-name "malibu-green-deploy" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = "us-east-1"
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$acct = (aws sts get-caller-identity --query Account --output text).Trim()
if ($acct -ne $GreenAccount) { throw "Expected green account $GreenAccount, got $acct" }

Write-Host "Green deploy to account $acct (MALIBUROAD_GREEN_STACK=1 — no blue alias/CF mutation)"
$env:MALIBUROAD_GREEN_STACK = "1"

$prefix = "maliburoad"
$buckets = @(
    "$prefix-hub-static-$GreenAccount",
    "$prefix-ops-static-$GreenAccount",
    "$prefix-creatives-source-$GreenAccount",
    "$prefix-creatives-derived-$GreenAccount",
    "$prefix-fan-derived-$GreenAccount"
)
foreach ($b in $buckets) {
    $head = aws s3api head-bucket --bucket $b 2>$null
    if (-not $head) {
        Write-Host "Creating bucket $b..."
        aws s3api create-bucket --bucket $b --region us-east-1 | Out-Null
        aws s3api put-bucket-versioning --bucket $b --versioning-configuration Status=Enabled | Out-Null
    }
}

& (Join-Path $PSScriptRoot "deploy-aws.ps1")