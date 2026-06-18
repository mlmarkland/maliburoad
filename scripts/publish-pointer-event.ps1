# Publish Malibu pointer change to corporate EventBridge (EPS rebuild trigger).
param(
    [string]$Pointer = "infra/green/LATEST-PHASE2.json",
    [string]$Vertical = "malibu",
    [string]$Status = "updated",
    [string]$BusName = "markland-corporate-events",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
if ($Profile) { $env:AWS_PROFILE = $Profile }

$now = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$detail = @{
    vertical = $Vertical
    pointer = $Pointer
    status = $Status
    updated_at = $now
    account = "371397508650"
} | ConvertTo-Json -Compress

$entry = @{
    Source = "markland.$Vertical"
    DetailType = "PointerChanged"
    Detail = $detail
    EventBusName = $BusName
} | ConvertTo-Json -Compress

aws events put-events --entries "[$entry]"
Write-Host "Published PointerChanged $Pointer on $BusName"

# Optional: trigger Harness EPS rebuild locally
$HarnessRoot = "C:\dev\markland-makato-harness"
if (Test-Path "$HarnessRoot\scripts\on_pointer_changed.py") {
    python "$HarnessRoot\scripts\on_pointer_changed.py" 2>$null
}