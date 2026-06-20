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
    [string]$SecretsRegion = "us-east-1"
)

$ErrorActionPreference = "Stop"
if ($Profile) { $env:AWS_PROFILE = $Profile }

function Get-SecretValueIfExists {
    param([string]$SecretId)
    try {
        aws secretsmanager get-secret-value --secret-id $SecretId --region $SecretsRegion --query SecretString --output text 2>$null
    } catch {
        $null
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

$xBearer = Resolve-PlacementSecret -SmName "maliburoad/placement/x_bearer_token" -EnvName "X_BEARER_TOKEN"
$telegramBot = Resolve-PlacementSecret -SmName "maliburoad/placement/telegram_bot_token" -EnvName "TELEGRAM_BOT_TOKEN"
$telegramChat = Resolve-PlacementSecret -SmName "maliburoad/placement/telegram_chat_id" -EnvName "TELEGRAM_CHAT_ID"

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