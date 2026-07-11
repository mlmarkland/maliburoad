# Ensure SM secret for agent curation reuses maliburoad-imagine xAI key (Grok 4.5).
# Creates/updates maliburoad/gen/agent_curation in green.
param(
    [string]$GreenAccount = "371397508650",
    [string]$SourceSecret = "maliburoad-imagine",
    [string]$TargetSecret = "maliburoad/gen/agent_curation",
    [string]$Profile = "markland-deploy",
    [string]$Region = "us-east-1"
)
$ErrorActionPreference = "Stop"

function Set-GreenCreds {
  Remove-Item Env:AWS_ACCESS_KEY_ID,Env:AWS_SECRET_ACCESS_KEY,Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue
  $env:AWS_DEFAULT_REGION = $Region
  $env:AWS_PROFILE = $Profile
  $assumed = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name ensure-curation-secret `
    --output json | ConvertFrom-Json
  $env:AWS_ACCESS_KEY_ID = $assumed.Credentials.AccessKeyId
  $env:AWS_SECRET_ACCESS_KEY = $assumed.Credentials.SecretAccessKey
  $env:AWS_SESSION_TOKEN = $assumed.Credentials.SessionToken
  Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue
}

# Prefer reading source from green (replicate scripts usually put imagine there)
$key = $null
$sourceAccount = "green"
try {
  Set-GreenCreds
  $raw = aws secretsmanager get-secret-value --secret-id $SourceSecret --query SecretString --output text 2>$null
  if ($raw -and $raw -ne "None") { $key = $raw }
} catch {}

if (-not $key) {
  # Fall back to caller's default profile (god / deploy home)
  Remove-Item Env:AWS_ACCESS_KEY_ID,Env:AWS_SECRET_ACCESS_KEY,Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue
  $env:AWS_PROFILE = $Profile
  $env:AWS_DEFAULT_REGION = $Region
  $raw = aws secretsmanager get-secret-value --secret-id $SourceSecret --query SecretString --output text 2>$null
  if ($raw -and $raw -ne "None") {
    $key = $raw
    $sourceAccount = "profile-default"
  }
}

if (-not $key) { throw "Could not read $SourceSecret from green or profile $Profile" }

# Normalize to plain API key
try {
  $j = $key | ConvertFrom-Json
  if ($j.'maliburoad-imagine') { $key = $j.'maliburoad-imagine' }
  elseif ($j.api_key) { $key = $j.api_key }
  elseif ($j.XAI_API_KEY) { $key = $j.XAI_API_KEY }
  elseif ($j.xai_api_key) { $key = $j.xai_api_key }
} catch {}

$payload = @{
  XAI_API_KEY = "$key"
  model_default = "grok-4"
  note = "Agent curation plane — same xAI key as maliburoad-imagine; Grok 4.5/4 for captions + character bios"
  source_secret = $SourceSecret
  source_account = $sourceAccount
} | ConvertTo-Json -Compress

Set-GreenCreds
aws secretsmanager describe-secret --secret-id $TargetSecret 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
  aws secretsmanager put-secret-value --secret-id $TargetSecret --secret-string $payload | Out-Null
  Write-Host "Updated $TargetSecret in $GreenAccount (from $sourceAccount/$SourceSecret)"
} else {
  aws secretsmanager create-secret --name $TargetSecret --secret-string $payload --description "Malibu agent curation Grok/xAI key" | Out-Null
  Write-Host "Created $TargetSecret in $GreenAccount (from $sourceAccount/$SourceSecret)"
}
Write-Host "Rekognition: no secret needed — uses AWS API with runner IAM (DetectFaces)."
