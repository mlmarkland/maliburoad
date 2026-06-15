# Proxy /s/* and /fan/share/* from hub CloudFront to API (share landings on canonical domain).
param(
    [string]$DistributionId = "",
    [string]$ApiOriginDomain = "api.montgomerymarkland.com",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$StatusPath = Join-Path $RepoRoot "infra" "LATEST-STATUS.json"

if (-not $DistributionId) {
    if (Test-Path $StatusPath) {
        $status = Get-Content $StatusPath -Raw | ConvertFrom-Json
        $DistributionId = $status.cloudFrontDistributionId
    }
    if (-not $DistributionId) { $DistributionId = "E2NCP6GFMOAJZT" }
}

$ApiOriginId = "maliburoad-api"
$SharePaths = @("/s/*", "/fan/share/*")

Write-Host "Patching CloudFront $DistributionId for share paths -> $ApiOriginDomain"

$raw = aws cloudfront get-distribution-config --id $DistributionId --region $Region --output json
$parsed = $raw | ConvertFrom-Json
$cfg = $parsed.DistributionConfig
$etag = $parsed.ETag

$apiOrigin = $cfg.Origins.Items | Where-Object { $_.Id -eq $ApiOriginId } | Select-Object -First 1
if (-not $apiOrigin) {
    $cfg.Origins.Quantity = [int]$cfg.Origins.Quantity + 1
    $cfg.Origins.Items += [pscustomobject]@{
        Id                   = $ApiOriginId
        DomainName           = $ApiOriginDomain
        OriginPath           = ""
        CustomHeaders        = @{ Quantity = 0 }
        CustomOriginConfig   = @{
            HTTPPort             = 80
            HTTPSPort            = 443
            OriginProtocolPolicy = "https-only"
            OriginSslProtocols   = @{ Quantity = 1; Items = @("TLSv1.2") }
            OriginReadTimeout    = 30
            OriginKeepaliveTimeout = 5
        }
        ConnectionAttempts   = 3
        ConnectionTimeout    = 10
        OriginShield         = @{ Enabled = $false }
        OriginAccessControlId = ""
    }
    Write-Host "Added origin $ApiOriginId"
} else {
    Write-Host "Origin $ApiOriginId already present"
}

function New-ShareCacheBehavior([string]$PathPattern) {
    [pscustomobject]@{
        PathPattern               = $PathPattern
        TargetOriginId            = $ApiOriginId
        ViewerProtocolPolicy      = "redirect-to-https"
        AllowedMethods            = @{
            Quantity      = 2
            Items         = @("GET", "HEAD")
            CachedMethods = @{ Quantity = 2; Items = @("GET", "HEAD") }
        }
        SmoothStreaming           = $false
        Compress                  = $true
        LambdaFunctionAssociations = @{ Quantity = 0 }
        FunctionAssociations      = @{ Quantity = 0 }
        FieldLevelEncryptionId    = ""
        GrpcConfig                = @{ Enabled = $false }
        TrustedSigners            = @{ Enabled = $false; Quantity = 0 }
        TrustedKeyGroups          = @{ Enabled = $false; Quantity = 0 }
        ForwardedValues           = @{
            QueryString         = $false
            Cookies             = @{ Forward = "none" }
            Headers             = @{ Quantity = 0 }
            QueryStringCacheKeys = @{ Quantity = 0 }
        }
        MinTTL                    = 0
        DefaultTTL                = 300
        MaxTTL                    = 3600
    }
}

$existing = @()
if ($cfg.CacheBehaviors -and $cfg.CacheBehaviors.Items) {
    $existing = @($cfg.CacheBehaviors.Items)
}

$added = 0
foreach ($path in $SharePaths) {
    $found = $existing | Where-Object { $_.PathPattern -eq $path } | Select-Object -First 1
    if ($found) {
        if ($found.TargetOriginId -ne $ApiOriginId) {
            $found.TargetOriginId = $ApiOriginId
            Write-Host "Updated cache behavior $path -> $ApiOriginId"
            $added++
        } else {
            Write-Host "Cache behavior $path already routes to API"
        }
        continue
    }
    $existing = , (New-ShareCacheBehavior $path) + $existing
    Write-Host "Added cache behavior $path"
    $added++
}

if ($added -eq 0 -and $apiOrigin) {
    Write-Host "CloudFront share routing already configured."
    exit 0
}

$cfg.CacheBehaviors = @{
    Quantity = $existing.Count
    Items    = $existing
}

$tmp = Join-Path $env:TEMP "maliburoad-cf-share-$DistributionId.json"
# ConvertTo-Json depth must cover nested cache behavior objects
$cfg | ConvertTo-Json -Depth 12 | Set-Content $tmp -Encoding utf8

aws cloudfront update-distribution `
    --id $DistributionId `
    --if-match $etag `
    --distribution-config "file://$tmp" `
    --region $Region | Out-Null

Remove-Item $tmp -Force -ErrorAction SilentlyContinue
Write-Host "CloudFront updated — share links resolve on www.montgomerymarkland.com/s/{id}"