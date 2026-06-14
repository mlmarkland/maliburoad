# Sync generative adapter API keys to AWS Secrets Manager (PR-11f BYOK).
param(
    [string]$SecretsFile = "gen-secrets.local.json",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$Path = if ([System.IO.Path]::IsPathRooted($SecretsFile)) { $SecretsFile } else { Join-Path $RepoRoot $SecretsFile }

if (-not (Test-Path $Path)) {
    throw "Secrets file not found: $Path`nCreate JSON like: { `"grok_imagine`": `"sk-...`", `"runway`": `"...`" }"
}

$payload = Get-Content $Path -Raw | ConvertFrom-Json
$adapters = @("grok_imagine", "runway", "luma", "kling", "pika", "midjourney")
$synced = 0

foreach ($adapter in $adapters) {
    $value = $payload.$adapter
    if (-not $value) { continue }
    $name = "maliburoad/gen/${adapter}_api_key"
    $exists = $false
    try {
        aws secretsmanager describe-secret --secret-id $name --region $Region | Out-Null
        $exists = $true
    } catch {
        $exists = $false
    }

    if ($exists) {
        aws secretsmanager put-secret-value --secret-id $name --secret-string $value --region $Region | Out-Null
        Write-Host "Updated $name"
    } else {
        aws secretsmanager create-secret --name $name --secret-string $value --region $Region | Out-Null
        Write-Host "Created $name"
    }
    $synced++
}

if ($synced -eq 0) {
    Write-Warning "No adapter keys found in $Path"
} else {
    Write-Host "Synced $synced adapter key(s) to Secrets Manager ($Region)"
}