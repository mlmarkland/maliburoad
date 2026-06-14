# Build 1080p24 HLS mezzanine from a source MP4 (PR-11a).
param(
    [string]$Source,
    [string]$OutDir,
    [string]$SourceDir = "fan-ingest",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent

function Resolve-Ffmpeg {
    $cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $bundled = Join-Path $PSScriptRoot "tools\ffmpeg\bin\ffmpeg.exe"
    if (Test-Path $bundled) { return $bundled }

    $toolsDir = Join-Path $PSScriptRoot "tools\ffmpeg"
    New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
    $zip = Join-Path $env:TEMP "ffmpeg-full.zip"
    Write-Host "Downloading portable FFmpeg..."
    Invoke-WebRequest -Uri "https://github.com/GyanD/codexffmpeg/releases/download/8.1.1/ffmpeg-8.1.1-full_build.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath $toolsDir -Force
    $inner = Get-ChildItem $toolsDir -Directory | Select-Object -First 1
    if ($inner) {
        if (Test-Path "$toolsDir\bin") { Remove-Item "$toolsDir\bin" -Recurse -Force }
        Move-Item "$($inner.FullName)\bin" "$toolsDir\bin" -Force
        Remove-Item $inner.FullName -Recurse -Force
    }
    return $bundled
}

if (-not $Source) {
    $patterns = @(
        (Join-Path $RepoRoot "$SourceDir\trailers\*.mp4"),
        (Join-Path $RepoRoot "$SourceDir\film\source\*.mp4")
    )
    $found = $patterns | ForEach-Object { Get-ChildItem $_ -ErrorAction SilentlyContinue } |
        Sort-Object Length -Descending |
        Select-Object -First 1
    if ($found) { $Source = $found.FullName }
}

if (-not $Source -or -not (Test-Path $Source)) {
    throw "No source MP4 found. Pass -Source or drop files in $SourceDir/film/source/ or $SourceDir/trailers/"
}

if (-not $OutDir) {
    $OutDir = Join-Path $RepoRoot "$SourceDir\film\mezzanine"
}

$playlist = Join-Path $OutDir "master.m3u8"
if ((Test-Path $playlist) -and -not $Force) {
    Write-Host "Mezzanine already exists at $OutDir (use -Force to rebuild)."
    exit 0
}

if (Test-Path $OutDir) {
    Get-ChildItem $OutDir -File | Where-Object { $_.Name -ne ".gitkeep" } | Remove-Item -Force
} else {
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
}

$ffmpeg = Resolve-Ffmpeg
$ffprobe = Join-Path (Split-Path $ffmpeg) "ffprobe.exe"

Write-Host "Source: $Source"
Write-Host "Output: $OutDir"

$probe = & $ffprobe -v quiet -print_format json -show_format -show_streams $Source | ConvertFrom-Json
$duration = [double]$probe.format.duration
Write-Host ("Duration: {0:N1}s" -f $duration)

Write-Host "Encoding 1080p24 HLS (6s segments)..."
& $ffmpeg -y -i $Source `
    -vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=24" `
    -c:v libx264 -preset medium -crf 20 -profile:v main -level 4.0 `
    -g 48 -keyint_min 48 -sc_threshold 0 `
    -c:a aac -ar 48000 -b:a 128k `
    -f hls -hls_time 6 -hls_list_size 0 `
    -hls_segment_filename (Join-Path $OutDir "1080p_%03d.ts") `
    (Join-Path $OutDir "1080p.m3u8")

$master = @"
#EXTM3U
#EXT-X-VERSION:3
#EXT-X-STREAM-INF:BANDWIDTH=5000000,RESOLUTION=1920x1080,CODECS="avc1.4d401f,mp4a.40.2"
1080p.m3u8
"@
Set-Content -Path $playlist -Value $master.Trim() -NoNewline

$segCount = (Get-ChildItem $OutDir -Filter "*.ts").Count
Write-Host "Mezzanine ready: $playlist ($segCount segments)"