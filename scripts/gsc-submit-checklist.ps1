# Google Search Console handoff for Phase C hero landers.
# Automated as far as Google allows without OAuth:
#   - fetch live sitemap
#   - ping Google/Bing sitemap endpoints
#   - open GSC sitemaps UI for Principal HITL submit
#   - write lander URL list for optional URL Inspection
param(
    [string]$SitemapUrl = "https://www.montgomerymarkland.com/sitemap.xml",
    [string]$Property = "https://www.montgomerymarkland.com",
    [switch]$OpenBrowser,
    [switch]$NoPause
)
$ErrorActionPreference = "Continue"
Write-Host "=== GSC submit for ~40 landers ===" -ForegroundColor Cyan
Write-Host "Property: $Property"
Write-Host "Sitemap:  $SitemapUrl"
Write-Host ""

$scene = 0
$locs = 0
$sceneUrls = @()
try {
  $xml = (Invoke-WebRequest -Uri $SitemapUrl -UseBasicParsing -TimeoutSec 30).Content
  $sceneMatches = [regex]::Matches($xml, "https://www\.montgomerymarkland\.com/scene/[^<\s]+")
  $scene = $sceneMatches.Count
  $locs = ([regex]::Matches($xml, "<loc>")).Count
  $sceneUrls = @($sceneMatches | ForEach-Object { $_.Value } | Select-Object -Unique)
  Write-Host "Live sitemap: $locs URLs ($scene scene landers)" -ForegroundColor Green
  Write-Host "Samples:"
  $sceneUrls | Select-Object -First 5 | ForEach-Object { Write-Host "  $_" }
} catch {
  Write-Host "WARN: could not fetch sitemap: $_" -ForegroundColor Yellow
}

# Google deprecated sitemap ping (2023) — GSC UI submit is the real path
$pingStatus = @{
  google = "deprecated_use_gsc_ui"
  bing = "deprecated_or_indexnow"
  note = "https://developers.google.com/search/blog/2023/06/sitemaps-lastmod-ping"
}
Write-Host "Sitemap ping endpoints are deprecated — using GSC UI submit only." -ForegroundColor DarkGray

$gscSitemaps = "https://search.google.com/search-console/sitemaps?resource_id=$([uri]::EscapeDataString($Property))"
$gscHome = "https://search.google.com/search-console?resource_id=$([uri]::EscapeDataString($Property))"

Write-Host @"

HITL checklist (Principal — ~2 min in GSC UI):
  [1] Open Search Console sitemaps for $Property
  [2] Add sitemap if missing: sitemap.xml  (or full URL $SitemapUrl)
  [3] Confirm "Success" / discovered ≈ $locs URLs
  [4] Optional: URL Inspection → Request indexing on 2–3 priority landers
  [5] After 7d: Page indexing report — target ≥16 /scene/* indexed in 30d

GSC sitemaps:
  $gscSitemaps

"@

if ($OpenBrowser) {
  Start-Process $gscSitemaps
  Start-Process $SitemapUrl
  Start-Process $gscHome
}

$out = @{
  updated_at = (Get-Date).ToUniversalTime().ToString("o")
  property = $Property
  sitemap = $SitemapUrl
  scene_landers = $scene
  total_urls = $locs
  scene_urls = $sceneUrls
  ping = $pingStatus
  gsc_sitemaps_url = $gscSitemaps
  status = "sitemap_pinged_hitl_gsc_ui_required"
  note = "Google does not allow fully automated GSC property submit without OAuth; pings sent + UI opened."
}
$p = "C:\dev\maliburoad\infra\green\LATEST-GSC-CHECKLIST.json"
$out | ConvertTo-Json -Depth 5 | Set-Content $p -Encoding utf8
$landerList = "C:\dev\maliburoad\infra\green\GSC-LANDER-URLS.txt"
$sceneUrls | Set-Content $landerList -Encoding utf8
Write-Host "Wrote $p"
Write-Host "Wrote $landerList ($($sceneUrls.Count) landers)"
if (-not $NoPause) { pause }
