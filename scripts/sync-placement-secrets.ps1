# Sync placement secrets to Malibu green Lambda environment.
param(
    [string]$FunctionName = "maliburoad-api",
    [string]$GreenAccount = "371397508650",
    [string]$SesFrom = "ops@marklandmakato.one",
    [string]$SesReplyTo = "montgomery@marklandmakato.one",
    [string]$SesRecipients = "montgomery@marklandmakato.one",
    [string]$SesCrossAccountRole = "arn:aws:iam::100002491542:role/maliburoad-ses-sender",
    [string]$PlacementMode = "stub",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$SecretsProfile = "",
    [string]$SecretsRegion = "us-east-1"
)

$ErrorActionPreference = "Stop"
if ($Profile) { $env:AWS_PROFILE = $Profile }

function Get-SecretValueIfExists {
    param([string]$SecretId, [string]$UseProfile = $(if ($SecretsProfile) { $SecretsProfile } else { $Profile }))
    $prev = $env:AWS_PROFILE
    try {
        if ($UseProfile) { $env:AWS_PROFILE = $UseProfile } else { Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue }
        $out = aws secretsmanager get-secret-value --secret-id $SecretId --region $SecretsRegion --query SecretString --output text 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        $out
    } finally {
        if ($prev) { $env:AWS_PROFILE = $prev } else { Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue }
    }
}

function Resolve-PlacementSecret {
    param([string]$SmName, [string]$EnvName)
    $fromEnv = [Environment]::GetEnvironmentVariable($EnvName)
    if ($fromEnv) { return $fromEnv }
    $fromSm = Get-SecretValueIfExists -SecretId $SmName
    if ($fromSm -and $fromSm -ne "None") { return $fromSm }
    return $null
}

function Resolve-TelegramSecrets {
    $bot = [Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN")
    $chat = [Environment]::GetEnvironmentVariable("TELEGRAM_CHAT_ID")
    if ($bot -and $chat) { return @{ Bot = $bot; Chat = $chat } }

    $bundleRaw = Get-SecretValueIfExists -SecretId "TG-Malibu-Road-Ops-Bot"
    if (-not $bundleRaw) {
        $bundleRaw = Get-SecretValueIfExists -SecretId "TG-Malibu-Road-Ops-Bot" -UseProfile "default"
    }
    if ($bundleRaw -and $bundleRaw -ne "None") {
        try {
            $bundle = $bundleRaw | ConvertFrom-Json
            if ($bundle.TELEGRAM_BOT_TOKEN -and $bundle.TELEGRAM_CHAT_ID) {
                return @{ Bot = $bundle.TELEGRAM_BOT_TOKEN; Chat = $bundle.TELEGRAM_CHAT_ID }
            }
            if ($bundle.TELEGRAM_BOT_TOKEN) { $bot = $bundle.TELEGRAM_BOT_TOKEN }
            if ($bundle.TELEGRAM_CHAT_ID) { $chat = $bundle.TELEGRAM_CHAT_ID }
        } catch { }
    }

    if (-not $bot) { $bot = Resolve-PlacementSecret -SmName "maliburoad/placement/telegram_bot_token" -EnvName "TELEGRAM_BOT_TOKEN" }
    if (-not $chat) { $chat = Resolve-PlacementSecret -SmName "maliburoad/placement/telegram_chat_id" -EnvName "TELEGRAM_CHAT_ID" }
    return @{ Bot = $bot; Chat = $chat }
}

function Resolve-XBearerToken {
    $fromEnv = [Environment]::GetEnvironmentVariable("X_BEARER_TOKEN")
    if ($fromEnv) { return $fromEnv }

    foreach ($secretId in @("maliburoad/placement/x_bearer_token", "X_BEARER_TOKEN")) {
        $raw = Get-SecretValueIfExists -SecretId $secretId
        if (-not $raw) { $raw = Get-SecretValueIfExists -SecretId $secretId -UseProfile "default" }
        if (-not $raw -or $raw -eq "None") { continue }
        try {
            $json = $raw | ConvertFrom-Json
            if ($json.X_BEARER_TOKEN) { return $json.X_BEARER_TOKEN }
        } catch { }
        return $raw
    }
    return $null
}

$xBearer = Resolve-XBearerToken
$telegram = Resolve-TelegramSecrets
$telegramBot = $telegram.Bot
$telegramChat = $telegram.Chat

$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "sync-placement-secrets" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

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