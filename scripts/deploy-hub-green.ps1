# Public hub static deploy to green bucket + CloudFront invalidation
param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$HubCfId = "E1CEMD37AH0RFZ"
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$HubBucket = "maliburoad-hub-static-$GreenAccount"

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "hub-green-deploy" `
    --profile markland-deploy `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

Push-Location $RepoRoot
try {
    node scripts/fetch-hero-thumbs.mjs
    npm run build:hub
    npm run verify:seo
    $HubDist = Join-Path $RepoRoot "hub" "dist"
    Write-Host "Syncing hub to s3://$HubBucket..."
    aws s3 sync $HubDist "s3://$HubBucket" --delete --region $Region
    Write-Host "Invalidating CloudFront $HubCfId..."
    aws cloudfront create-invalidation --distribution-id $HubCfId --paths "/index.html" "/review.html" "/like/mulholland-drive.html" "/js/studio.js" "/*" | Out-Null
    Write-Host "Hub deployed to green."
} finally {
    Pop-Location
}