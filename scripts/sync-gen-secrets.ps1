# Sync generative adapter API keys to Malibu green Secrets Manager (PR-11f BYOK).
param(
    [string]$SecretsFile = "gen-secrets.local.json",
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$Path = if ([System.IO.Path]::IsPathRooted($SecretsFile)) { $SecretsFile } else { Join-Path $RepoRoot $SecretsFile }

if (-not (Test-Path $Path)) {
    throw "Secrets file not found: $Path`nCreate JSON like: { `"grok_imagine`": `"sk-...`", `"runway`": `"...`" }"
}

if ($Profile) { $env:AWS_PROFILE = $Profile }
$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "sync-gen-secrets" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

function Ensure-GreenSecret([string]$Name, [string]$Body) {
    $exists = aws secretsmanager describe-secret --secret-id $Name --region $Region 2>$null
    if ($exists) {
        aws secretsmanager put-secret-value --secret-id $Name --secret-string $Body --region $Region | Out-Null
        Write-Host "Updated $Name"
    } else {
        aws secretsmanager create-secret --name $Name --secret-string $Body --tags Key=Project,Value=maliburoad Key=Plane,Value=gen --region $Region | Out-Null
        Write-Host "Created $Name"
    }
}

$payload = Get-Content $Path -Raw | ConvertFrom-Json
$adapters = @("grok_imagine", "runway", "luma", "kling", "pika", "midjourney")
$synced = 0

foreach ($adapter in $adapters) {
    $value = $payload.$adapter
    if (-not $value) { continue }
    if ($adapter -eq "grok_imagine") {
        Ensure-GreenSecret "maliburoad-imagine" $value
        Ensure-GreenSecret "maliburoad/gen/grok_imagine_api_key" $value
    } elseif ($adapter -eq "kling" -and $value -is [string] -and $value.Trim().StartsWith("{")) {
        Ensure-GreenSecret "maliburoad/gen/kling_api_key" $value
    } else {
        Ensure-GreenSecret "maliburoad/gen/${adapter}_api_key" $value
    }
    $synced++
}

if ($synced -eq 0) {
    Write-Warning "No adapter keys found in $Path"
} else {
    Write-Host "Synced $synced adapter key(s) to green SM ($GreenAccount, $Region)"
}