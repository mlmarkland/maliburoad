# Set MARKLAND_OPERATOR_TOKEN on green API Lambda (idempotent)
param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1"
)
$ErrorActionPreference = "Stop"

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "op-token-setup" `
    --profile markland-deploy `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$secretName = "maliburoad/operator/token"
$existing = $null
try {
    $existing = aws secretsmanager describe-secret --secret-id $secretName --region $Region 2>$null
} catch {}

if (-not $existing) {
    $token = ([guid]::NewGuid().ToString("N")) + ([guid]::NewGuid().ToString("N"))
    aws secretsmanager create-secret --name $secretName --secret-string $token --region $Region | Out-Null
    Write-Host "Created secret $secretName"
} else {
    $token = aws secretsmanager get-secret-value --secret-id $secretName --region $Region --query SecretString --output text
    Write-Host "Using existing secret $secretName"
}

$harnessSecret = "markland/operator/malibu-adapter-token"
aws secretsmanager put-secret-value --secret-id $harnessSecret --secret-string $token --region $Region 2>$null
if ($LASTEXITCODE -ne 0) {
    aws secretsmanager create-secret --name $harnessSecret --secret-string $token --region $Region | Out-Null
    Write-Host "Created harness secret $harnessSecret"
} else {
    Write-Host "Dual-wrote token to harness secret $harnessSecret"
}

$cfg = aws lambda get-function-configuration --function-name maliburoad-api --region $Region | ConvertFrom-Json
$vars = @{}
if ($cfg.Environment.Variables) {
    $cfg.Environment.Variables.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
}
$vars["MARKLAND_OPERATOR_TOKEN"] = $token.Trim()
$vars["OPERATOR_TOKEN_SECRET_NAME"] = $harnessSecret

$envJson = ($vars.GetEnumerator() | ForEach-Object {
    $v = [string]$_.Value -replace '\\', '\\\\' -replace '"', '\"'
    """$($_.Key)"":""$v"""
}) -join ","
$envPayload = "{""Variables"":{$envJson}}"

Start-Sleep -Seconds 8
aws lambda update-function-configuration `
    --function-name maliburoad-api `
    --environment $envPayload `
    --region $Region | Out-Null
Write-Host "Lambda MARKLAND_OPERATOR_TOKEN configured."