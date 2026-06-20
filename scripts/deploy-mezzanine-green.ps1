# Deploy PR-11i mezzanine pipeline to Malibu green member account.
param(
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$GreenAccount = "371397508650",
    [switch]$SkipImageBuild,
    [switch]$SkipLambda
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$RoleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"

if ($Profile) { $env:AWS_PROFILE = $Profile }
Write-Host "Assuming $RoleArn for mezzanine green deploy..."
$creds = aws sts assume-role --role-arn $RoleArn --role-session-name "malibu-mezzanine-green" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = "us-east-1"
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$acct = (aws sts get-caller-identity --query Account --output text).Trim()
if ($acct -ne $GreenAccount) { throw "Expected green $GreenAccount, got $acct" }

$bucket = "maliburoad-creatives-source-$GreenAccount"
$head = aws s3api head-bucket --bucket $bucket 2>$null
if (-not $head) {
    Write-Host "Creating bucket $bucket..."
    aws s3api create-bucket --bucket $bucket --region us-east-1 | Out-Null
}

$args = @()
if ($SkipImageBuild) { $args += "-SkipImageBuild" }
if ($SkipLambda) { $args += "-SkipLambda" }
& (Join-Path $PSScriptRoot "deploy-mezzanine-pipeline.ps1") @args

$deploy = Get-Content (Join-Path $Root "infra\mezzanine-pipeline\LATEST-DEPLOY.json") -Raw | ConvertFrom-Json
$greenDeploy = @{
    deployedAt = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    green_account = $GreenAccount
    stateMachineArn = $deploy.stateMachineArn
    clusterArn = $deploy.clusterArn
    sourceBucket = $deploy.sourceBucket
    driveImage = $deploy.driveImage
    sceneImage = $deploy.sceneImage
    mediaconvertRoleArn = $deploy.mediaconvertRoleArn
    subnetIds = $deploy.subnetIds
    securityGroupId = $deploy.securityGroupId
    god_legacy = "infra/mezzanine-pipeline/LATEST-DEPLOY.json"
} | ConvertTo-Json -Depth 5
$outPath = Join-Path $Root "infra\green\LATEST-MEZZANINE-DEPLOY.json"
$greenDeploy | Set-Content -Path $outPath -Encoding utf8

$profilesPath = Join-Path $Root "data\mezzanine-profiles.json"
if (Test-Path $profilesPath) {
    aws s3 cp $profilesPath "s3://$bucket/config/mezzanine-profiles.json" --content-type application/json
}

Write-Host "Green mezzanine deploy pointer: infra/green/LATEST-MEZZANINE-DEPLOY.json"