# API Lambda code update on green member account
param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1"
)
$ErrorActionPreference = "Stop"

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "api-green-deploy" `
    --profile markland-deploy `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

& (Join-Path $PSScriptRoot "deploy-api-lambda-only.ps1")