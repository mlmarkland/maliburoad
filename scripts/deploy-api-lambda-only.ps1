# Quick API Lambda code update (no hub/ops/fan-extract) — green account
param(
    [string]$GreenAccount = "371397508650",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)
$ErrorActionPreference = "Stop"
$Region = "us-east-1"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$BuildDir = Join-Path $RepoRoot "deploy\lambda"
$ZipPath = Join-Path $RepoRoot "deploy\maliburoad-api.zip"

if (Test-Path $BuildDir) { Remove-Item $BuildDir -Recurse -Force }
New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null

pip install -r (Join-Path $RepoRoot "services\api\requirements-lambda.txt") `
    -t $BuildDir `
    --platform manylinux2014_x86_64 `
    --implementation cp `
    --python-version 3.12 `
    --only-binary=:all: `
    --upgrade `
    --quiet

Copy-Item -Recurse (Join-Path $RepoRoot "services\api\app") $BuildDir
Copy-Item -Recurse (Join-Path $RepoRoot "services\api\data") $BuildDir
$TaxonomySrc = Join-Path $RepoRoot "data\character-taxonomy.json"
if (Test-Path $TaxonomySrc) {
    Copy-Item $TaxonomySrc (Join-Path $BuildDir "data\character-taxonomy.json") -Force
}
$CastBibleSrc = Join-Path $RepoRoot "data\cast-bible.json"
if (Test-Path $CastBibleSrc) {
    Copy-Item $CastBibleSrc (Join-Path $BuildDir "data\cast-bible.json") -Force
}
Copy-Item (Join-Path $RepoRoot "hub\platforms.json") $BuildDir

if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $BuildDir "*") -DestinationPath $ZipPath -Force

# Always deploy to green member account
Remove-Item Env:AWS_ACCESS_KEY_ID,Env:AWS_SECRET_ACCESS_KEY,Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue
$env:AWS_PROFILE = $Profile
$creds = (aws sts assume-role --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" --role-session-name deploy-api-lambda-only --output json | ConvertFrom-Json).Credentials
$env:AWS_ACCESS_KEY_ID = $creds.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

Write-Host "Updating maliburoad-api in green $GreenAccount..."
aws lambda update-function-code --function-name maliburoad-api --zip-file "fileb://$ZipPath" --region $Region | Out-Null
aws lambda wait function-updated --function-name maliburoad-api
aws lambda update-function-configuration `
    --function-name maliburoad-api `
    --handler app.main.handler `
    --timeout 300 `
    --region $Region | Out-Null
Write-Host "API Lambda updated in green (timeout 300s)."
