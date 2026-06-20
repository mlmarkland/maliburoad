# One-time: copy placement secrets from god SM to green SM.
param(
    [string]$GreenAccount = "371397508650",
    [string]$GodProfile = "default",
    [string]$DeployProfile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Region = "us-east-1"

function Read-GodSecret([string]$SecretId) {
    $prev = $env:AWS_PROFILE
    try {
        $env:AWS_PROFILE = $GodProfile
        $raw = aws secretsmanager get-secret-value --secret-id $SecretId --region $Region --query SecretString --output text 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $raw -or $raw -eq "None") { return $null }
        $raw
    } finally {
        if ($prev) { $env:AWS_PROFILE = $prev } else { Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue }
    }
}

function Ensure-GreenSecret([string]$Name, [string]$JsonBody) {
    if ($DryRun) {
        Write-Host "[dry-run] would upsert green secret $Name"
        return
    }
    $exists = aws secretsmanager describe-secret --secret-id $Name --region $Region 2>$null
    if ($exists) {
        aws secretsmanager put-secret-value --secret-id $Name --secret-string $JsonBody --region $Region | Out-Null
        Write-Host "Updated $Name"
    } else {
        aws secretsmanager create-secret --name $Name --secret-string $JsonBody --tags Key=Project,Value=maliburoad --region $Region | Out-Null
        Write-Host "Created $Name"
    }
}

# Read from god
$tgRaw = Read-GodSecret "TG-Malibu-Road-Ops-Bot"
$xRaw = Read-GodSecret "X_BEARER_TOKEN"
if (-not $tgRaw) { throw "Could not read TG-Malibu-Road-Ops-Bot from god profile $GodProfile" }
if (-not $xRaw) { throw "Could not read X_BEARER_TOKEN from god profile $GodProfile" }

$tg = $tgRaw | ConvertFrom-Json
$telegramJson = (@{
    TELEGRAM_BOT_TOKEN = $tg.TELEGRAM_BOT_TOKEN
    TELEGRAM_CHAT_ID = $tg.TELEGRAM_CHAT_ID
} | ConvertTo-Json -Compress)

$xToken = $xRaw
try {
    $xParsed = $xRaw | ConvertFrom-Json
    if ($xParsed.X_BEARER_TOKEN) { $xToken = $xParsed.X_BEARER_TOKEN }
} catch { }
$xJson = (@{ X_BEARER_TOKEN = $xToken } | ConvertTo-Json -Compress)

# Assume green
if ($DeployProfile) { $env:AWS_PROFILE = $DeployProfile }
$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "replicate-placement-secrets" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

Ensure-GreenSecret "maliburoad/placement/telegram" $telegramJson
Ensure-GreenSecret "maliburoad/placement/x" $xJson
Write-Host "Placement secrets replicated to green $GreenAccount"