# Publish infra/green/LATEST-MEZZANINE.json to green S3 config (runtime authority).
param(
    [string]$PointerPath = "infra/green/LATEST-MEZZANINE.json",
    [string]$GreenAccount = "371397508650",
    [string]$Bucket = "",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$local = Join-Path $Root $PointerPath
if (-not (Test-Path $local)) { throw "Pointer not found: $local" }
if (-not $Bucket) { $Bucket = "maliburoad-creatives-source-$GreenAccount" }

if ($Profile) { $env:AWS_PROFILE = $Profile }
$creds = aws sts assume-role --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" --role-session-name "publish-mezzanine-pointer" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$key = "config/LATEST-MEZZANINE.json"
aws s3 cp $local "s3://$Bucket/$key" --content-type application/json --region $Region
Write-Host "Published $PointerPath -> s3://$Bucket/$key"