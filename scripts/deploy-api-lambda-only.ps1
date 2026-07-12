# Quick API Lambda code update (no hub/ops/fan-extract) - green account
param(
    [string]$GreenAccount = "371397508650",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)
$ErrorActionPreference = "Stop"
$Region = "us-east-1"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$BuildDir = Join-Path $RepoRoot "deploy\lambda"
$ZipPath = Join-Path $RepoRoot "deploy\maliburoad-api.zip"

if (Test-Path $BuildDir) { Remove-Item $BuildDir -Recurse -Force }
New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null

pip install -r (Join-Path $RepoRoot "services\api\requirements-lambda.txt") `
    -t $BuildDir `
    --platform manylinux2014_x86_64 `
    --implementation cp `
    --python-version 3.12 `
    --only-binary=:all: `
    --upgrade `
    --quiet

Copy-Item -Recurse (Join-Path $RepoRoot "services\api\app") $BuildDir
Copy-Item -Recurse (Join-Path $RepoRoot "services\api\data") $BuildDir

# AVN desk local fallbacks (voice bank, bindings, scene-054 showcase) when S3 lag
$DataDir = Join-Path $BuildDir "data"
New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
$GreenDir = Join-Path $RepoRoot "infra\green"
foreach ($name in @(
    "LATEST-IDENTITY-BINDINGS.json",
    "LATEST-VOICE-BANK.json",
    "LATEST-VOICE-IDENTITY-JOB.json",
    "LATEST-VOICE-BY-SCENE.json",
    "LATEST-SCENE-TAG-ENRICH.json",
    "LATEST-AVN-SWARM-VERIFY.json",
    "LATEST-DOROTHY-360-STATUS.json",
    "LATEST-DOROTHY-360-BANK.json"
)) {
    $src = Join-Path $GreenDir $name
    if (Test-Path $src) {
        Copy-Item $src (Join-Path $DataDir $name) -Force
    }
}
$TaxonomySrc = Join-Path $RepoRoot "data\character-taxonomy.json"
if (Test-Path $TaxonomySrc) {
    Copy-Item $TaxonomySrc (Join-Path $BuildDir "data\character-taxonomy.json") -Force
}
$CastBibleSrc = Join-Path $RepoRoot "data\cast-bible.json"
if (Test-Path $CastBibleSrc) {
    Copy-Item $CastBibleSrc (Join-Path $BuildDir "data\cast-bible.json") -Force
}
$CastBibleApi = Join-Path $RepoRoot "services\api\data\cast-bible.json"
if (Test-Path $CastBibleApi) {
    New-Item -ItemType Directory -Path (Join-Path $BuildDir "data") -Force | Out-Null
    Copy-Item $CastBibleApi (Join-Path $BuildDir "data\cast-bible.json") -Force
}
Copy-Item (Join-Path $RepoRoot "hub\platforms.json") $BuildDir

# ffmpeg/ffprobe for chunked identity film expand on Lambda
$BinDir = Join-Path $BuildDir "bin"
New-Item -ItemType Directory -Path $BinDir -Force | Out-Null
$FfmpegSrc = Join-Path $RepoRoot "deploy\ffmpeg-linux\ffmpeg"
$FfprobeSrc = Join-Path $RepoRoot "deploy\ffmpeg-linux\ffprobe"
if (Test-Path $FfmpegSrc) {
    Copy-Item $FfmpegSrc (Join-Path $BinDir "ffmpeg") -Force
    Write-Host "Packaged Lambda ffmpeg from deploy/ffmpeg-linux"
} else {
    Write-Host "WARN: deploy/ffmpeg-linux/ffmpeg missing - film chunks need FFMPEG_PATH"
}
if (Test-Path $FfprobeSrc) {
    Copy-Item $FfprobeSrc (Join-Path $BinDir "ffprobe") -Force
}

if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $BuildDir "*") -DestinationPath $ZipPath -Force

# Always deploy to green member account
Remove-Item Env:AWS_ACCESS_KEY_ID,Env:AWS_SECRET_ACCESS_KEY,Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue
$env:AWS_PROFILE = $Profile
$creds = (aws sts assume-role --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" --role-session-name deploy-api-lambda-only --output json | ConvertFrom-Json).Credentials
$env:AWS_ACCESS_KEY_ID = $creds.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

# Zip includes ffmpeg (~80MB) - must use S3 (direct upload limit 50MB)
$DeployBucket = "maliburoad-creatives-source-$GreenAccount"
$DeployKey = "_deploy/maliburoad-api.zip"
Write-Host "Uploading package to s3://$DeployBucket/$DeployKey ..."
aws s3 cp $ZipPath "s3://$DeployBucket/$DeployKey" --region $Region
Write-Host "Updating maliburoad-api in green $GreenAccount from S3..."
aws lambda update-function-code `
    --function-name maliburoad-api `
    --s3-bucket $DeployBucket `
    --s3-key $DeployKey `
    --region $Region | Out-Null
aws lambda wait function-updated --function-name maliburoad-api

# Merge env vars (preserve secrets) + set FFMPEG_PATH for chunked film expand
$existing = aws lambda get-function-configuration --function-name maliburoad-api --region $Region --output json | ConvertFrom-Json
$vars = @{}
if ($existing.Environment -and $existing.Environment.Variables) {
    $existing.Environment.Variables.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
}
$vars["FFMPEG_PATH"] = "/var/task/bin/ffmpeg"
$vars["AGENT_CURATION_JOB_S3"] = "1"
$envFile = Join-Path $env:TEMP "maliburoad-api-env.json"
@{ Variables = $vars } | ConvertTo-Json -Compress -Depth 5 | Set-Content -Path $envFile -Encoding ascii
aws lambda update-function-configuration `
    --function-name maliburoad-api `
    --handler app.main.handler `
    --timeout 300 `
    --environment "file://$envFile" `
    --region $Region | Out-Null
Write-Host "API Lambda updated in green (timeout 300s, FFMPEG_PATH set)."
