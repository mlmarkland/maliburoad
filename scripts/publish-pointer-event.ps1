# DEPRECATED (D2b): delegate to harness canonical publish script.
param(
    [string]$Pointer = "infra/green/LATEST-PHASE2.json",
    [string]$Vertical = "malibu",
    [string]$Status = "updated",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)
$ErrorActionPreference = "Stop"
Write-Warning "maliburoad/scripts/publish-pointer-event.ps1 is deprecated — use markland-makato-harness/scripts/publish-pointer-event.ps1"
$HarnessScript = "C:\dev\markland-makato-harness\scripts\publish-pointer-event.ps1"
if (-not (Test-Path $HarnessScript)) {
    throw "Harness publish script not found: $HarnessScript"
}
& $HarnessScript -Pointer $Pointer -Vertical $Vertical -Status $Status -Profile $Profile