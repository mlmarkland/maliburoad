# Start PR-11i cloud mezzanine pipeline (Drive -> S3 -> MediaConvert -> scene detect -> catalog).
param(
    [Parameter(Mandatory = $true)]
    [string]$DriveFileId,
    [string]$DriveResourceKey = "",
    [string]$DriveUrl = "",
    [string]$Region = "us-east-1",
    [string]$SourceKey = "fan/film/source/MalibuRoad_MotionPicture.mp4",
    [string]$LocalFilename = "MalibuRoad_MotionPicture.mp4",
    [switch]$SkipDriveIngest,
    [switch]$SkipMediaConvert,
    [switch]$NoWait
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$DeployStatus = Join-Path $RepoRoot "infra\mezzanine-pipeline\LATEST-DEPLOY.json"

if (Test-Path $DeployStatus) {
    $deploy = Get-Content $DeployStatus -Raw | ConvertFrom-Json
    $StateMachineArn = $deploy.stateMachineArn
    $Bucket = $deploy.sourceBucket
} else {
    $Account = (aws sts get-caller-identity --query Account --output text).Trim()
    $StateMachineArn = "arn:aws:states:${Region}:${Account}:stateMachine:maliburoad-mezzanine-pipeline"
    $Bucket = "maliburoad-creatives-source-$Account"
}

$inputObj = @{
    drive_file_id      = $DriveFileId
    drive_resource_key = $DriveResourceKey
    source_s3_bucket   = $Bucket
    source_s3_key      = $SourceKey
    local_filename     = $LocalFilename
    mezzanine_s3_prefix = "fan/film/mezzanine/"
    scenes_s3_key      = "fan/film/scenes.json"
    catalog_s3_key     = "fan/catalog.json"
    detect_threshold    = "15"
    skip_drive_ingest   = $false
    skip_mediaconvert   = $false
}
if ($DriveUrl) {
    $inputObj.drive_url = $DriveUrl
}
if ($SkipDriveIngest) {
    $inputObj.skip_drive_ingest = $true
}
if ($SkipMediaConvert) {
    $inputObj.skip_mediaconvert = $true
    $inputObj.skip_drive_ingest = $true
}

$inputFile = Join-Path $env:TEMP "maliburoad-mezzanine-input.json"
$inputObj | ConvertTo-Json -Depth 4 | Set-Content -Path $inputFile -Encoding utf8

$execName = "feature-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
Write-Host "Starting mezzanine pipeline: $execName"
Write-Host "  State machine: $StateMachineArn"
Write-Host "  Source: s3://$Bucket/$SourceKey"
if ($SkipDriveIngest) {
    Write-Host "  Skipping Drive ingest (source must already exist on S3)"
}
if ($SkipMediaConvert) {
    Write-Host "  Skipping MediaConvert (mezzanine HLS must already exist on S3)"
}

$execArn = (aws stepfunctions start-execution `
    --state-machine-arn $StateMachineArn `
    --name $execName `
    --input "file://$inputFile" `
    --region $Region `
    --query executionArn `
    --output text).Trim()

Write-Host "Execution ARN: $execArn"

if ($NoWait) {
    Write-Host "Use: aws stepfunctions describe-execution --execution-arn $execArn --region $Region"
    exit 0
}

$pollSec = 60
do {
    Start-Sleep -Seconds $pollSec
    $desc = aws stepfunctions describe-execution --execution-arn $execArn --region $Region --output json | ConvertFrom-Json
    $status = $desc.status
    Write-Host ("  [{0}] status: {1}" -f (Get-Date -Format "HH:mm:ss"), $status)
} while ($status -eq "RUNNING")

if ($status -ne "SUCCEEDED") {
    Write-Host "Execution failed."
    if ($desc.cause) { Write-Host "Cause: $($desc.cause)" }
    if ($desc.error) { Write-Host "Error: $($desc.error)" }
    exit 1
}

Write-Host ""
Write-Host "Cloud mezzanine pipeline completed."
Write-Host "  Mezzanine: s3://$Bucket/fan/film/mezzanine/master.m3u8"
Write-Host "  Scenes:    s3://$Bucket/fan/film/scenes.json"
Write-Host "  Catalog:   s3://$Bucket/fan/catalog.json"