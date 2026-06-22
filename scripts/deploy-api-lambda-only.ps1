# Quick API Lambda code update (no hub/ops/fan-extract)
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
$TaxonomySrc = Join-Path $RepoRoot "data\character-taxonomy.json"
if (Test-Path $TaxonomySrc) {
    Copy-Item $TaxonomySrc (Join-Path $BuildDir "data\character-taxonomy.json") -Force
}
$CastBibleSrc = Join-Path $RepoRoot "data\cast-bible.json"
if (Test-Path $CastBibleSrc) {
    Copy-Item $CastBibleSrc (Join-Path $BuildDir "data\cast-bible.json") -Force
}
Copy-Item (Join-Path $RepoRoot "hub\platforms.json") $BuildDir

if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $BuildDir "*") -DestinationPath $ZipPath -Force

Write-Host "Updating maliburoad-api..."
aws lambda update-function-code --function-name maliburoad-api --zip-file "fileb://$ZipPath" --region $Region | Out-Null
aws lambda update-function-configuration `
    --function-name maliburoad-api `
    --handler app.main.handler `
    --timeout 300 `
    --region $Region | Out-Null
Write-Host "API Lambda updated (timeout 300s)."