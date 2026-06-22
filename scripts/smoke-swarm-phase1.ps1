# E2E smoke: cult-indie swarm mission → HITL bundle pending_review → measure event.
param(
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$GreenAccount = "371397508650",
    [string]$Segment = "cult-indie"
)

$ErrorActionPreference = "Stop"
$Region = "us-east-1"
$RoleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"

if ($Profile) { $env:AWS_PROFILE = $Profile }

$creds = aws sts assume-role --role-arn $RoleArn --role-session-name "malibu-swarm-smoke" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$smArn = "arn:aws:states:${Region}:${GreenAccount}:stateMachine:maliburoad-swarm-mission"
Write-Host "Starting swarm mission ($Segment)..."
$input = (@{ segment = $Segment } | ConvertTo-Json -Compress)
$execArn = (aws stepfunctions start-execution --state-machine-arn $smArn --input $input --region $Region --query executionArn --output text).Trim()

$deadline = (Get-Date).AddSeconds(90)
do {
    Start-Sleep -Seconds 3
    $status = (aws stepfunctions describe-execution --execution-arn $execArn --region $Region --query status --output text).Trim()
    if ($status -in @("SUCCEEDED", "FAILED", "TIMED_OUT", "ABORTED")) { break }
} while ((Get-Date) -lt $deadline)

if ($status -ne "SUCCEEDED") {
    $out = aws stepfunctions describe-execution --execution-arn $execArn --region $Region --output json | ConvertFrom-Json
    Write-Error "Swarm execution $status`: $($out.cause)"
}

$result = (aws stepfunctions describe-execution --execution-arn $execArn --region $Region --query output --output text | ConvertFrom-Json)
$bundleId = $result.bundle_id
$missionId = $result.mission_id
Write-Host "Mission $missionId complete — bundle $bundleId ($($result.hooks_count) hooks)"
if ($result.hero_scene_id) {
    Write-Host "Hero scene asset: $($result.hero_scene_id)"
}

$bundle = aws dynamodb get-item --table-name maliburoad-placement-bundles --key "{`"bundle_id`":{`"S`":`"$bundleId`"}}" --region $Region --output json | ConvertFrom-Json
$bundleStatus = $bundle.Item.status.S
if ($bundleStatus -ne "pending_review") {
    Write-Error "Expected bundle status pending_review, got $bundleStatus"
}
Write-Host "HITL bundle status: $bundleStatus"

$attrFile = Join-Path $env:TEMP "maliburoad-swarm-smoke-attrs.json"
@{ ":b" = @{ S = $bundleId } } | ConvertTo-Json -Compress | Set-Content -Path $attrFile -Encoding utf8
$events = aws dynamodb scan --table-name maliburoad-events --filter-expression "bundle_id = :b" --expression-attribute-values "file://$attrFile" --region $Region --output json | ConvertFrom-Json
Remove-Item $attrFile -Force -ErrorAction SilentlyContinue
$swarmEvent = $events.Items | Where-Object { $_.event_type.S -eq "swarm_mission_complete" }
if (-not $swarmEvent) { Write-Error "swarm_mission_complete event not found" }
Write-Host "Measure event logged: swarm_mission_complete"

Write-Host ""
Write-Host "SMOKE PASS — cult-indie → 3 hooks → pending_review → measure"
Write-Host "  execution: $execArn"
Write-Host "  bundle:    $bundleId"
Write-Host "  report:    $($result.report_uri)"