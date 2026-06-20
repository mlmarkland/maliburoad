# Sync placement secrets to Malibu green Lambda environment (green SM only).
param(
    [string]$FunctionName = "maliburoad-api",
    [string]$GreenAccount = "371397508650",
    [string]$SesFrom = "ops@marklandmakato.one",
    [string]$SesReplyTo = "montgomery@marklandmakato.one",
    [string]$SesRecipients = "montgomery@marklandmakato.one",
    [string]$SesCrossAccountRole = "arn:aws:iam::100002491542:role/maliburoad-ses-sender",
    [string]$PlacementMode = "stub",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$SecretsRegion = "us-east-1"
)

$ErrorActionPreference = "Stop"
if ($Profile) { $env:AWS_PROFILE = $Profile }

$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "sync-placement-secrets" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $SecretsRegion
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

function Get-GreenSecret([string]$SecretId) {
    $out = aws secretsmanager get-secret-value --secret-id $SecretId --region $SecretsRegion --query SecretString --output text 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $out -or $out -eq "None") { return $null }
    $out
}

function Resolve-TelegramFromGreen {
    $bot = [Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN")
    $chat = [Environment]::GetEnvironmentVariable("TELEGRAM_CHAT_ID")
    if ($bot -and $chat) { return @{ Bot = $bot; Chat = $chat } }
    $raw = Get-GreenSecret "maliburoad/placement/telegram"
    if (-not $raw) { return @{ Bot = $null; Chat = $null } }
    $bundle = $raw | ConvertFrom-Json
    return @{ Bot = $bundle.TELEGRAM_BOT_TOKEN; Chat = $bundle.TELEGRAM_CHAT_ID }
}

function Resolve-XFromGreen {
    $fromEnv = [Environment]::GetEnvironmentVariable("X_BEARER_TOKEN")
    if ($fromEnv) { return $fromEnv }
    $raw = Get-GreenSecret "maliburoad/placement/x"
    if (-not $raw) { return $null }
    try {
        $json = $raw | ConvertFrom-Json
        if ($json.X_BEARER_TOKEN) { return $json.X_BEARER_TOKEN }
    } catch { }
    return $raw
}

$xBearer = Resolve-XFromGreen
$telegram = Resolve-TelegramFromGreen
$telegramBot = $telegram.Bot
$telegramChat = $telegram.Chat

$vars = @{
    PLACEMENT_MODE = $PlacementMode
    SES_FROM_EMAIL = $SesFrom
    SES_REPLY_TO = $SesReplyTo
    SES_RECIPIENTS = $SesRecipients
    SES_REGION = "us-east-1"
    SES_CROSS_ACCOUNT_ROLE_ARN = $SesCrossAccountRole
    CORPORATE_EVENT_BUS = "markland-corporate-events"
}
if ($xBearer) { $vars["X_BEARER_TOKEN"] = $xBearer }
if ($telegramBot) { $vars["TELEGRAM_BOT_TOKEN"] = $telegramBot }
if ($telegramChat) { $vars["TELEGRAM_CHAT_ID"] = $telegramChat }

$current = aws lambda get-function-configuration --function-name $FunctionName --output json | ConvertFrom-Json
$merged = @{}
if ($current.Environment.Variables) {
    $current.Environment.Variables.PSObject.Properties | ForEach-Object { $merged[$_.Name] = $_.Value }
}
foreach ($k in $vars.Keys) { $merged[$k] = $vars[$k] }

$envJson = ($merged.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ","
aws lambda update-function-configuration --function-name $FunctionName --environment "Variables={$envJson}"
Write-Host "Updated $FunctionName placement env (mode=$PlacementMode, x=$([bool]$xBearer), telegram=$([bool]($telegramBot -and $telegramChat)))"