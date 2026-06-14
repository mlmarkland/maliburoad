# Sync placement adapter credentials from .env to Lambda environment (maliburoad-api).
# Never commit real secrets. Run after updating .env locally.
param(
    [string]$LambdaName = "maliburoad-api",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$envFile = Join-Path $PSScriptRoot ".." ".env"
if (-not (Test-Path $envFile)) { throw "Missing .env — copy from .env.example" }

Get-Content $envFile | ForEach-Object {
    if ($_ -match '^([^#=]+)=(.*)$') { Set-Item -Path "env:$($matches[1].Trim())" -Value $matches[2].Trim() }
}

$current = aws lambda get-function-configuration --function-name $LambdaName --region $Region --query Environment.Variables --output json | ConvertFrom-Json
$vars = @{}
$current.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }

$placementKeys = @(
    "PLACEMENT_MODE", "SES_FROM_EMAIL", "SES_REPLY_TO", "SES_RECIPIENTS",
    "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "X_BEARER_TOKEN"
)
foreach ($key in $placementKeys) {
    $val = (Get-Item -Path "env:$key" -ErrorAction SilentlyContinue).Value
    if ($null -ne $val -and $val -ne "") { $vars[$key] = $val }
}

$pairs = ($vars.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ","
aws lambda update-function-configuration --function-name $LambdaName --region $Region --environment "Variables={$pairs}" | Out-Null
Write-Host "Updated Lambda $LambdaName placement env vars (secrets not printed)."