# Dual Sprint C principal pack: Stage 1 swarm verify + Who-is-talking voice demo.
# Optional -DeleteEndpoint tears down ECAPA SageMaker after the demo (cost stop).
param(
    [string]$HarnessRoot = "C:\dev\markland-makato-harness",
    [string]$MalibuRoot = "C:\dev\maliburoad",
    [switch]$SkipEcapa,
    [switch]$DeleteEndpoint
)
$ErrorActionPreference = "Stop"

Write-Host "=== 1) Swarm Stage 1 verify ===" -ForegroundColor Cyan
python "$HarnessRoot\scripts\run-avn-swarm-verify.py" --malibu-root $MalibuRoot
$v = $LASTEXITCODE
$md = Join-Path $HarnessRoot "docs\handoff\AVN-SWARM-VERIFY-READABLE.md"
Write-Host "VERIFY: $md  $(if ($v -eq 0) { 'PASS' } else { 'FAIL' })"

Write-Host "=== 2) Voice Who-is-talking demo ===" -ForegroundColor Cyan
$demoArgs = @{}
if ($SkipEcapa) { $demoArgs.SkipEcapa = $true }
& "$MalibuRoot\scripts\demo-voice-who-is-talking.ps1" @demoArgs
$d = $LASTEXITCODE
$html = Join-Path $MalibuRoot "infra\green\demo\avn-voice-who-is-talking.html"
Write-Host "DEMO:   $html"

if ($DeleteEndpoint) {
    Write-Host "Deleting ECAPA endpoint (stop billing)..." -ForegroundColor Yellow
    & "$MalibuRoot\scripts\deploy-voice-embed-endpoint.ps1" -DeleteEndpoint -SkipBuild
}

exit [Math]::Max($v, $d)
