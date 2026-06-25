# Ops command center static deploy to green bucket + CloudFront invalidation
param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$OpsCfId = "E3ISMOC7JSJG7C"
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$OpsBucket = "maliburoad-ops-static-$GreenAccount"

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "ops-green-deploy" `
    --profile markland-deploy `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$env:MALIBUROAD_OPS_URL = "https://ops.montgomerymarkland.com"
Push-Location $RepoRoot
try {
    npm run build:ops
    $OpsDist = Join-Path $RepoRoot "ops" "dist"
    Write-Host "Syncing ops to s3://$OpsBucket..."
    aws s3 sync $OpsDist "s3://$OpsBucket" --delete --region $Region
    Write-Host "Invalidating CloudFront $OpsCfId..."
    aws cloudfront create-invalidation --distribution-id $OpsCfId --paths "/catalog.html" "/film-intel.html" "/js/hitl.js" "/js/film-intel.js" "/hitl.html" "/js/*" "/css/*" | Out-Null
    Write-Host "Ops deployed to green."
} finally {
    Pop-Location
}