# GoDaddy DNS helpers — requires GODADDY_API_KEY, GODADDY_API_SECRET, GODADDY_DOMAIN in .env
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("list", "www-cloudfront", "api-gateway")]
    [string]$Action,
    [string]$CloudFrontDomain = "d2350wzxhnzd8k.cloudfront.net",
    [string]$ApiGatewayDomain = "d-hyry13m8o0.execute-api.us-east-1.amazonaws.com"
)

$ErrorActionPreference = "Stop"
$envFile = Join-Path $PSScriptRoot ".." ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^([^#=]+)=(.*)$') { Set-Item -Path "env:$($matches[1].Trim())" -Value $matches[2].Trim() }
    }
}
$key = $env:GODADDY_API_KEY
$secret = $env:GODADDY_API_SECRET
$domain = $env:GODADDY_DOMAIN
if (-not $key -or -not $secret -or -not $domain) { throw "Missing GODADDY_* vars in .env" }
$auth = @{ Authorization = "sso-key ${key}:${secret}" }

switch ($Action) {
    "list" {
        Invoke-RestMethod -Uri "https://api.godaddy.com/v1/domains/$domain/records" -Headers $auth | ConvertTo-Json -Depth 4
    }
    "www-cloudfront" {
        $body = "[{`"data`":`"$CloudFrontDomain`",`"ttl`":600}]"
        Invoke-RestMethod -Method PUT -Uri "https://api.godaddy.com/v1/domains/$domain/records/CNAME/www" -Headers ($auth + @{"Content-Type"="application/json"}) -Body $body
        Write-Host "www -> $CloudFrontDomain"
    }
    "api-gateway" {
        $body = "[{`"data`":`"$ApiGatewayDomain`",`"ttl`":600}]"
        Invoke-RestMethod -Method PUT -Uri "https://api.godaddy.com/v1/domains/$domain/records/CNAME/api" -Headers ($auth + @{"Content-Type"="application/json"}) -Body $body
        Write-Host "api -> $ApiGatewayDomain"
    }
}