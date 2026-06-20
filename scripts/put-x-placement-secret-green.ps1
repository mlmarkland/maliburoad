# Write maliburoad/placement/x to GREEN Secrets Manager only (371397508650).
param(
    [string]$JsonPath = $(Join-Path (Split-Path $PSScriptRoot -Parent) "deploy\x-placement.json"),
    [string]$GreenAccount = "371397508650",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $JsonPath)) {
    throw "Missing $JsonPath — copy scripts/x-placement-secret.example.json and fill OAuth 1.0 keys."
}

$raw = Get-Content $JsonPath -Raw | ConvertFrom-Json
if ($raw.X_API_KEY -match '^(PASTE|paste)') {
    throw "deploy/x-placement.json still has placeholders — paste real X OAuth 1.0 keys first."
}

if ($Profile) { $env:AWS_PROFILE = $Profile }
$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "put-x-placement-green" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = "us-east-1"
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$acct = (aws sts get-caller-identity --query Account --output text).Trim()
if ($acct -ne $GreenAccount) { throw "Expected green $GreenAccount, got $acct" }

$exists = aws secretsmanager describe-secret --secret-id maliburoad/placement/x 2>$null
if ($exists) {
    aws secretsmanager put-secret-value --secret-id maliburoad/placement/x --secret-string file://$JsonPath | Out-Null
    Write-Host "Updated green secret maliburoad/placement/x in account $acct"
} else {
    aws secretsmanager create-secret --name maliburoad/placement/x --secret-string file://$JsonPath --tags Key=Project,Value=maliburoad | Out-Null
    Write-Host "Created green secret maliburoad/placement/x in account $acct"
}

$arn = aws secretsmanager describe-secret --secret-id maliburoad/placement/x --query ARN --output text
Write-Host "ARN: $arn"
if ($arn -notmatch ":${GreenAccount}:") { throw "ARN is not green account — aborting." }