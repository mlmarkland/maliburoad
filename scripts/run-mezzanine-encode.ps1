# Trigger green mezzanine encode for a profile.
param(
    [Parameter(Mandatory = $true)]
    [string]$Profile,
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$DeployProfile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [switch]$SkipDriveIngest,
    [switch]$SkipSceneDetect,
    [switch]$NoWait
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$profilesPath = Join-Path $Root "data\mezzanine-profiles.json"
$deployPath = Join-Path $Root "infra\green\LATEST-MEZZANINE-DEPLOY.json"
if (-not (Test-Path $deployPath)) {
    $deployPath = Join-Path $Root "infra\mezzanine-pipeline\LATEST-DEPLOY.json"
}
$deploy = Get-Content $deployPath -Raw | ConvertFrom-Json
$profiles = (Get-Content $profilesPath -Raw | ConvertFrom-Json).profiles
if (-not $profiles.$Profile) { throw "Unknown profile: $Profile" }
$p = $profiles.$Profile

$runId = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$prefix = $p.output_prefix_template -replace '\{run_id\}', $runId
$bucket = $deploy.sourceBucket
if (-not $bucket) { $bucket = "maliburoad-creatives-source-$GreenAccount" }

$inputObj = @{
    source_s3_bucket = $bucket
    source_s3_key = $p.source_key
    local_filename = "MalibuRoad_MotionPicture.mp4"
    mezzanine_s3_prefix = $prefix
    scenes_s3_key = "fan/film/scenes-$Profile-$runId.json"
    catalog_s3_key = "fan/catalog.json"
    detect_threshold = $p.detect_threshold
    skip_drive_ingest = $true
    skip_mediaconvert = $false
    profile_id = $Profile
    run_id = $runId
}
if ($SkipDriveIngest) { $inputObj.skip_drive_ingest = $true }
if ($SkipSceneDetect -or -not $p.scene_detect) {
    $inputObj.skip_scene_detect = $true
}

if ($DeployProfile) { $env:AWS_PROFILE = $DeployProfile }
$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "mezzanine-encode" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$inputFile = Join-Path $env:TEMP "maliburoad-mezzanine-$runId.json"
$inputObj | ConvertTo-Json -Depth 5 | Set-Content -Path $inputFile -Encoding utf8
$smArn = $deploy.stateMachineArn
$execName = "$Profile-$runId"
Write-Host "Starting $Profile encode: $execName"
Write-Host "  Output prefix: s3://$bucket/$prefix"
$execArn = (aws stepfunctions start-execution --state-machine-arn $smArn --name $execName --input "file://$inputFile" --region $Region --query executionArn --output text).Trim()

if ($NoWait) {
    Write-Host "Execution started: $execArn"
    exit 0
}

do {
    Start-Sleep -Seconds 30
    $status = (aws stepfunctions describe-execution --execution-arn $execArn --region $Region --query status --output text).Trim()
    Write-Host "  status: $status"
} while ($status -in @("RUNNING"))

if ($status -ne "SUCCEEDED") {
    $detail = aws stepfunctions describe-execution --execution-arn $execArn --region $Region --output json | ConvertFrom-Json
    throw "Encode failed: $status — $($detail.cause)"
}

$pointerPath = Join-Path $Root "infra\green\LATEST-MEZZANINE.json"
$existing = $null
if (Test-Path $pointerPath) {
    $existing = Get-Content $pointerPath -Raw | ConvertFrom-Json
}
$pointerObj = [ordered]@{
    updated_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    status = "encode_complete_pending_promotion"
    green_account = $GreenAccount
    last_run = @{
        profile_id = $Profile
        run_id = $runId
        prefix = $prefix
        master_playlist_key = "${prefix}master.m3u8"
        execution_arn = $execArn
    }
    active_profile = $null
    active_prefix = $null
    master_playlist_key = $null
    source_key = $p.source_key
    promotion_requires_hitl = $true
    profiles = "data/mezzanine-profiles.json"
    deploy_script = "scripts/deploy-mezzanine-green.ps1"
    run_script = "scripts/run-mezzanine-encode.ps1"
}
if ($existing -and $existing.god_legacy) {
    $pointerObj["god_legacy"] = $existing.god_legacy
}
($pointerObj | ConvertTo-Json -Depth 6) | Set-Content -Path $pointerPath -Encoding utf8
$publishScript = Join-Path $Root "scripts\publish-mezzanine-pointer-green.ps1"
if (Test-Path $publishScript) {
    & $publishScript -PointerPath "infra\green\LATEST-MEZZANINE.json" -DeployProfile $DeployProfile
}
Write-Host "Encode SUCCEEDED — promote via LATEST-MEZZANINE.json after smoke"
Write-Host "  master: s3://$bucket/${prefix}master.m3u8"