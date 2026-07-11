# Publish local fan-catalog.json to green creatives SOURCE bucket (API SSOT mirror).
param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$Bucket = "maliburoad-creatives-source-371397508650",
    [string]$Key = "fan/catalog.json",
    [string]$Profile = "markland-deploy"
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$Local = Join-Path $RepoRoot "services\api\data\fan-catalog.json"
if (-not (Test-Path $Local)) { throw "missing $Local" }

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "publish-fan-catalog" `
    --profile $Profile `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

aws s3 cp $Local "s3://$Bucket/$Key" --content-type "application/json" --region $Region
aws s3api head-object --bucket $Bucket --key $Key --query "{Size:ContentLength,LastModified:LastModified,ETag:ETag}" --output json
Write-Host "Published s3://$Bucket/$Key"
Write-Host "NOTE: Lambda may cache catalog in /tmp until cold start — invoke health or wait for refresh."
