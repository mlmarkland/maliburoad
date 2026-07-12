# Who-is-talking demo: scene-054 film A/V (with sound) + ECAPA + HTML.
# Default timing comes from fan catalog (00:04:33–00:04:48) — do NOT force early-film window.
param(
    [string]$Profile = "markland-deploy",
    [string]$GreenAccount = "371397508650",
    [string]$Endpoint = "maliburoad-voice-embed",
    [string]$Region = "us-east-1",
    # $null = use catalog defaults (scene-054 @ 273s)
    [Nullable[double]]$StartSec = $null,
    [Nullable[double]]$DurationSec = $null,
    [switch]$SkipEcapa,
    [switch]$Strict,
    [switch]$ReuseVideo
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
    "--region", $Region
)
if ($null -ne $StartSec) { $pyArgs += @("--start-sec", "$StartSec") }
if ($null -ne $DurationSec) { $pyArgs += @("--duration-sec", "$DurationSec") }
if ($SkipEcapa) { $pyArgs += "--skip-ecapa" }
if ($Strict) { $pyArgs += "--strict" }
if ($ReuseVideo) { $pyArgs += "--reuse-video" }

Write-Host "== python demo_voice_who_is_talking.py (catalog scene-054 window) ==" -ForegroundColor Cyan
python @pyArgs
$code = $LASTEXITCODE
$html = Join-Path $Root "infra\green\demo\avn-voice-who-is-talking.html"
$ptr = Join-Path $Root "infra\green\LATEST-VOICE-DEMO.json"
Write-Host "HTML: $html"
Write-Host "POINTER: $ptr"
if (Test-Path $ptr) {
    $j = Get-Content $ptr -Raw | ConvertFrom-Json
    Write-Host "start_sec=$($j.start_sec) duration=$($j.duration_sec) video=$($j.video) video_has_audio=$($j.video_has_audio) ok=$($j.ok)"
}
exit $code
