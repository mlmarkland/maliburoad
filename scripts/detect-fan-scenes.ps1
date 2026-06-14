# Aggressive scene detection on fan mezzanine (PR-11b).
param(
    [string]$SourceDir = "fan-ingest",
    [string]$ApiUrl = "https://api.montgomerymarkland.com",
    [switch]$DetectOnly,
    [switch]$SkipUpload,
    [double]$Threshold = 15.0
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$SourcePath = if ([System.IO.Path]::IsPathRooted($SourceDir)) { $SourceDir } else { Join-Path $RepoRoot $SourceDir }

if (-not (Test-Path (Join-Path $SourcePath "film\mezzanine\master.m3u8"))) {
    throw "Mezzanine missing. Run build-mezzanine.ps1 or ingest-fan-catalog.ps1 first."
}

Write-Host "Running aggressive scene detect (threshold=$Threshold)..."
python (Join-Path $PSScriptRoot "detect_fan_scenes.py") `
    --source-dir $SourcePath `
    --threshold $Threshold

$scenesFile = Join-Path $SourcePath "film\scenes.json"
if (-not (Test-Path $scenesFile)) {
    throw "Scene detect did not produce film/scenes.json"
}

$apiScenes = @{
    scenes = (Get-Content $scenesFile -Raw | ConvertFrom-Json).scenes
}
$apiJson = $apiScenes | ConvertTo-Json -Depth 10
$syncTargets = @(
    (Join-Path $RepoRoot "services\api\data\fan-scenes.json"),
    (Join-Path $RepoRoot "hub\data\fan-scenes.json")
)
foreach ($target in $syncTargets) {
    Set-Content -Path $target -Value $apiJson -Encoding utf8
    Write-Host "Synced fan-scenes -> $target"
}

if ($DetectOnly) {
    Write-Host "DetectOnly — skipping catalog rebuild and upload."
    exit 0
}

& (Join-Path $PSScriptRoot "ingest-fan-catalog.ps1") `
    -SourceDir $SourceDir `
    -ApiUrl $ApiUrl `
    -RebuildCatalog `
    -SkipUpload:$SkipUpload