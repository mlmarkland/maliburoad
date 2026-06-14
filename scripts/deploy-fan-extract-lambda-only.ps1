# Quick fan-extract Lambda code update (PR-10d)
$ErrorActionPreference = "Stop"
$Region = "us-east-1"
$Account = (aws sts get-caller-identity --query Account --output text).Trim()
$RepoRoot = Split-Path $PSScriptRoot -Parent
$SourceBucket = "maliburoad-creatives-source-$Account"
$FanDerivedBucket = "maliburoad-fan-derived-$Account"
$FanExtractLambdaName = "maliburoad-fan-extract"

$FanExtractBuild = Join-Path $RepoRoot "deploy\fan-extract-lambda"
if (Test-Path $FanExtractBuild) { Remove-Item $FanExtractBuild -Recurse -Force }
New-Item -ItemType Directory -Path (Join-Path $FanExtractBuild "bin") -Force | Out-Null

pip install -r (Join-Path $RepoRoot "services\api\requirements-lambda.txt") `
    -t $FanExtractBuild `
    --platform manylinux2014_x86_64 `
    --implementation cp `
    --python-version 3.12 `
    --only-binary=:all: `
    --upgrade `
    --quiet

Copy-Item -Recurse (Join-Path $RepoRoot "services\api\app") $FanExtractBuild
Copy-Item (Join-Path $RepoRoot "services\lambda\fan_mezzanine_extract\handler.py") $FanExtractBuild

$FfmpegLinuxBin = Join-Path $RepoRoot "deploy\ffmpeg-linux\ffmpeg"
if (-not (Test-Path $FfmpegLinuxBin)) {
    throw "Missing $FfmpegLinuxBin — run full deploy-aws.ps1 once to bootstrap FFmpeg"
}
Copy-Item $FfmpegLinuxBin (Join-Path $FanExtractBuild "bin\ffmpeg")

$FanExtractZip = Join-Path $RepoRoot "deploy\maliburoad-fan-extract.zip"
if (Test-Path $FanExtractZip) { Remove-Item $FanExtractZip -Force }
Compress-Archive -Path (Join-Path $FanExtractBuild "*") -DestinationPath $FanExtractZip -Force

$FanExtractS3Key = "_deploy/maliburoad-fan-extract.zip"
Write-Host "Uploading to s3://$SourceBucket/$FanExtractS3Key..."
aws s3 cp $FanExtractZip "s3://$SourceBucket/$FanExtractS3Key" --region $Region | Out-Null

$FanExtractEnv = "FAN_EXTRACT_MODE=ffmpeg,CREATIVE_SOURCE_BUCKET=$SourceBucket,FAN_DERIVED_BUCKET=$FanDerivedBucket,MEZZANINE_SOURCE_KEY=fan/film/source/MalibuRoad_MotionPicture.mp4,FFMPEG_PATH=/var/task/bin/ffmpeg"
Write-Host "Updating $FanExtractLambdaName..."
aws lambda update-function-code --function-name $FanExtractLambdaName --s3-bucket $SourceBucket --s3-key $FanExtractS3Key --region $Region | Out-Null
Start-Sleep -Seconds 5
aws lambda update-function-configuration `
    --function-name $FanExtractLambdaName `
    --environment "Variables={$FanExtractEnv}" `
    --region $Region | Out-Null
Write-Host "Fan extract Lambda updated."