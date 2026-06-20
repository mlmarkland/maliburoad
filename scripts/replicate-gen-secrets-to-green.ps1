# One-time: copy generative adapter secrets from god SM to green SM.
param(
    [string]$GreenAccount = "371397508650",
    [string]$GodProfile = "default",
    [string]$DeployProfile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Region = "us-east-1"

# God secret names to replicate (Malibu only — never RINX/corporate).
$GodSecretNames = @(
    "maliburoad-imagine",
    "maliburoad/gen/grok_imagine_api_key",
    "maliburoad/gen/runway_api_key",
    "maliburoad/gen/luma_api_key",
    "maliburoad/gen/kling_api_key",
    "maliburoad/gen/pika_api_key",
    "maliburoad/gen/midjourney_api_key",
    "maliburoad-luma",
    "maliburoad-kling"
)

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

function Ensure-GreenSecret([string]$Name, [string]$Body) {
    if ($DryRun) {
        Write-Host "[dry-run] would upsert green secret $Name"
        return
    }
    $exists = aws secretsmanager describe-secret --secret-id $Name --region $Region 2>$null
    if ($exists) {
        aws secretsmanager put-secret-value --secret-id $Name --secret-string $Body --region $Region | Out-Null
        Write-Host "Updated $Name"
    } else {
        aws secretsmanager create-secret --name $Name --secret-string $Body --tags Key=Project,Value=maliburoad Key=Plane,Value=gen --region $Region | Out-Null
        Write-Host "Created $Name"
    }
}

$found = @{}
foreach ($name in $GodSecretNames) {
    $raw = Read-GodSecret $name
    if ($raw) { $found[$name] = $raw }
}

if (-not $found["maliburoad-imagine"]) {
    throw "maliburoad-imagine (Grok Imagine) not found in god profile $GodProfile — required for green gen"
}

if ($DeployProfile) { $env:AWS_PROFILE = $DeployProfile }
$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "replicate-gen-secrets" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

foreach ($entry in $found.GetEnumerator()) {
    Ensure-GreenSecret $entry.Key $entry.Value
}

Write-Host "Replicated $($found.Count) gen secret(s) to green $GreenAccount (Grok: $($found.ContainsKey('maliburoad-imagine')))"