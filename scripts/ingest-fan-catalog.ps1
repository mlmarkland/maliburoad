# Batch ingest fan catalog assets to creatives-source (PR-11a/11b).
param(
    [string]$SourceDir = "fan-ingest",
    [string]$ApiUrl = "https://api.montgomerymarkland.com",
    [switch]$RebuildCatalog,
    [switch]$BuildMezzanine,
    [switch]$DetectScenes,
    [switch]$SkipUpload,
    [switch]$ForceMezzanine
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$SourcePath = if ([System.IO.Path]::IsPathRooted($SourceDir)) { $SourceDir } else { Join-Path $RepoRoot $SourceDir }

if (-not (Test-Path $SourcePath)) {
    throw "SourceDir not found: $SourcePath"
}

function Resolve-Ffprobe {
    $cmd = Get-Command ffprobe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $bundled = Join-Path $PSScriptRoot "tools\ffmpeg\bin\ffprobe.exe"
    if (Test-Path $bundled) { return $bundled }
    & (Join-Path $PSScriptRoot "build-mezzanine.ps1") -SourceDir $SourceDir -Force:$false 2>$null | Out-Null
    if (Test-Path $bundled) { return $bundled }
    throw "ffprobe not found. Run build-mezzanine.ps1 once to bootstrap FFmpeg."
}

function Get-ContentType([string]$Path) {
    switch ([System.IO.Path]::GetExtension($Path).ToLower()) {
        ".png" { return "image/png" }
        ".jpg" { return "image/jpeg" }
        ".jpeg" { return "image/jpeg" }
        ".webp" { return "image/webp" }
        ".mp4" { return "video/mp4" }
        ".m3u8" { return "application/vnd.apple.mpegurl" }
        ".ts" { return "video/mp2t" }
        default { return "application/octet-stream" }
    }
}

function Upload-Presigned([string]$File, [string]$Key, [string]$ContentType) {
    $encodedKey = [System.Uri]::EscapeDataString($Key)
    $encodedType = [System.Uri]::EscapeDataString($ContentType)
    $url = "$ApiUrl/creative/upload-url?key=$encodedKey&content_type=$encodedType"
    $presign = Invoke-RestMethod -Uri $url -Method Get
    $bytes = [System.IO.File]::ReadAllBytes((Resolve-Path $File))
    Invoke-WebRequest -Uri $presign.upload_url -Method Put -Body $bytes -ContentType $ContentType | Out-Null
    return $presign.key
}

$mezzanineDir = Join-Path $SourcePath "film\mezzanine"
$hasMezzanine = Test-Path (Join-Path $mezzanineDir "master.m3u8")
if ($BuildMezzanine -or (-not $hasMezzanine)) {
    Write-Host "Building mezzanine HLS..."
    $buildArgs = @{
        SourceDir = $SourceDir
        Force     = $ForceMezzanine
    }
    & (Join-Path $PSScriptRoot "build-mezzanine.ps1") @buildArgs
    $hasMezzanine = Test-Path (Join-Path $mezzanineDir "master.m3u8")
}

if ($DetectScenes -and -not (Test-Path (Join-Path $SourcePath "film\scenes.json"))) {
    Write-Host "Running aggressive scene detect (PR-11b)..."
    python (Join-Path $PSScriptRoot "detect_fan_scenes.py") --source-dir $SourcePath
    $scenesDoc = Get-Content (Join-Path $SourcePath "film\scenes.json") -Raw | ConvertFrom-Json
    $apiScenes = @{ scenes = $scenesDoc.scenes } | ConvertTo-Json -Depth 10
    foreach ($target in @(
        (Join-Path $RepoRoot "services\api\data\fan-scenes.json"),
        (Join-Path $RepoRoot "hub\data\fan-scenes.json")
    )) {
        Set-Content -Path $target -Value $apiScenes -Encoding utf8
        Write-Host "Synced fan-scenes -> $target"
    }
}

$ffprobe = Resolve-Ffprobe
$catalogOut = Join-Path $SourcePath "_build\catalog.json"
Write-Host "Building catalog manifest..."
python (Join-Path $PSScriptRoot "fan_catalog_build.py") `
    --source-dir $SourcePath `
    --out $catalogOut `
    --ffprobe $ffprobe

$syncTargets = @(
    (Join-Path $RepoRoot "services\api\data\fan-catalog.json"),
    (Join-Path $RepoRoot "hub\data\fan-catalog.json")
)
foreach ($target in $syncTargets) {
    Copy-Item $catalogOut $target -Force
    Write-Host "Synced catalog -> $target"
}

Write-Host "Generating WebP thumbs (PR-11e)..."
python (Join-Path $PSScriptRoot "generate_fan_thumbs.py") `
    --catalog $catalogOut `
    --source-dir $SourcePath `
    --thumb-dir (Join-Path $SourcePath "thumbs")

if ($SkipUpload) {
    Write-Host "SkipUpload set — catalog built locally only."
    exit 0
}

$Account = (aws sts get-caller-identity --query Account --output text).Trim()
$Bucket = "maliburoad-creatives-source-$Account"
Write-Host "Uploading to s3://$Bucket/ ..."

$manifestPath = Join-Path $SourcePath "_build\upload-manifest.json"
if (-not (Test-Path $manifestPath)) {
    throw "Upload manifest missing. Re-run with -RebuildCatalog."
}
$manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json

$uploaded = 0
foreach ($item in $manifest) {
    $file = $item.file
    if (-not (Test-Path $file)) {
        Write-Warning "Skipping missing file: $file"
        continue
    }
    $key = $item.key
    $ct = if ($item.content_type) { $item.content_type } else { Get-ContentType $file }

    if ($key -like "fan/film/mezzanine/*") {
        $rel = $key.Substring("fan/film/mezzanine/".Length)
        aws s3 cp $file "s3://$Bucket/fan/film/mezzanine/$rel" --content-type $ct | Out-Null
    } else {
        Upload-Presigned -File $file -Key $key -ContentType $ct | Out-Null
    }
    $uploaded++
    Write-Host "  OK $key"
}

$catalogFile = Join-Path $SourcePath "_build\catalog.json"
Upload-Presigned -File $catalogFile -Key "fan/catalog.json" -ContentType "application/json" | Out-Null
Write-Host "  OK fan/catalog.json"

Write-Host ""
Write-Host "Ingest complete: $uploaded assets + catalog.json"
Write-Host "Hub/API copies: services/api/data/fan-catalog.json, hub/data/fan-catalog.json"