# Sync placement secrets to Malibu green Lambda environment.
param(
    [string]$FunctionName = "maliburoad-api",
    [string]$GreenAccount = "371397508650",
    [string]$SesFrom = "ops@marklandmakato.one",
    [string]$SesReplyTo = "montgomery@marklandmakato.one",
    [string]$SesRecipients = "montgomery@marklandmakato.one",
    [string]$SesCrossAccountRole = "arn:aws:iam::100002491542:role/maliburoad-ses-sender",
    [string]$PlacementMode = "stub",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
if ($Profile) { $env:AWS_PROFILE = $Profile }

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

$current = aws lambda get-function-configuration --function-name $FunctionName --output json | ConvertFrom-Json
$merged = @{}
if ($current.Environment.Variables) {
    $current.Environment.Variables.PSObject.Properties | ForEach-Object { $merged[$_.Name] = $_.Value }
}
foreach ($k in $vars.Keys) { $merged[$k] = $vars[$k] }

$envJson = ($merged.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ","
aws lambda update-function-configuration --function-name $FunctionName --environment "Variables={$envJson}"
Write-Host "Updated $FunctionName placement env (mode=$PlacementMode)"