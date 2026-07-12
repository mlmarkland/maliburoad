# Who-is-talking demo: short film clip + ECAPA SageMaker invoke + HTML report.
# Assumes green OrganizationAccountAccessRole via markland-deploy unless -SkipEcapa.
param(
    [string]$Profile = "markland-deploy",
    [string]$GreenAccount = "371397508650",
    [string]$Endpoint = "maliburoad-voice-embed",
    [string]$Region = "us-east-1",
    [double]$StartSec = 120,
    [double]$DurationSec = 8,
    [switch]$SkipEcapa,
    [switch]$Strict
)
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent

if (-not $SkipEcapa) {
    Write-Host "== Assume green $GreenAccount ==" -ForegroundColor Cyan
    foreach ($n in @("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE", "AWS_DEFAULT_PROFILE")) {
        Remove-Item "Env:$n" -ErrorAction SilentlyContinue
    }
    $assume = aws sts assume-role `
        --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
        --role-session-name "voice-demo" `
        --profile $Profile `
        --output json | ConvertFrom-Json
    if (-not $assume -or -not $assume.Credentials) {
        throw "sts assume-role failed for $GreenAccount via profile $Profile"
    }
    $env:AWS_ACCESS_KEY_ID = $assume.Credentials.AccessKeyId
    $env:AWS_SECRET_ACCESS_KEY = $assume.Credentials.SecretAccessKey
    $env:AWS_SESSION_TOKEN = $assume.Credentials.SessionToken
    $env:AWS_DEFAULT_REGION = $Region
}

$pyArgs = @(
    "$PSScriptRoot\demo_voice_who_is_talking.py",
    "--malibu-root", $Root,
    "--endpoint", $Endpoint,
    "--region", $Region,
    "--start-sec", "$StartSec",
    "--duration-sec", "$DurationSec"
)
if ($SkipEcapa) { $pyArgs += "--skip-ecapa" }
if ($Strict) { $pyArgs += "--strict" }

Write-Host "== python demo_voice_who_is_talking.py ==" -ForegroundColor Cyan
python @pyArgs
$code = $LASTEXITCODE
$html = Join-Path $Root "infra\green\demo\avn-voice-who-is-talking.html"
$ptr = Join-Path $Root "infra\green\LATEST-VOICE-DEMO.json"
Write-Host "HTML: $html"
Write-Host "POINTER: $ptr"
exit $code
