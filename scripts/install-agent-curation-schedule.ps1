# Nightly EventBridge → maliburoad-api agent_curation_run (PR-AC schedule)
param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$FunctionName = "maliburoad-api",
    [string]$RuleName = "maliburoad-agent-curation-nightly",
    [string]$Schedule = "cron(0 10 * * ? *)",  # 10:00 UTC daily
    [string]$Profile = "markland-deploy"
)
$ErrorActionPreference = "Stop"

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "install-agent-curation-sched" `
    --profile $Profile --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$fnArn = aws lambda get-function --function-name $FunctionName --query Configuration.FunctionArn --output text
Write-Host "Lambda $fnArn"

aws events put-rule --name $RuleName --schedule-expression $Schedule --state ENABLED --description "Malibu agent curation nightly (Grok+Rekognition autopublish)" | Out-Null

$targets = @{
  Rules = $RuleName
  Targets = @(
    @{
      Id = "1"
      Arn = $fnArn
      Input = '{"maliburoad_action":"agent_curation_run"}'
    }
  )
} | ConvertTo-Json -Depth 6 -Compress
$tf = Join-Path $env:TEMP "agent-curation-targets.json"
# AWS CLI expects Targets file format
@"
[
  {
    "Id": "1",
    "Arn": "$fnArn",
    "Input": "{\"maliburoad_action\":\"agent_curation_run\"}"
  }
]
"@ | Set-Content $tf -Encoding ascii
aws events put-targets --rule $RuleName --targets "file://$tf"

# Allow EventBridge to invoke Lambda
$sid = "eventbridge-$RuleName"
aws lambda add-permission `
  --function-name $FunctionName `
  --statement-id $sid `
  --action lambda:InvokeFunction `
  --principal events.amazonaws.com `
  --source-arn "arn:aws:events:${Region}:${GreenAccount}:rule/$RuleName" 2>$null

$out = @{
  updated_at = (Get-Date).ToUniversalTime().ToString("o")
  rule = $RuleName
  schedule = $Schedule
  function = $FunctionName
  function_arn = $fnArn
  input = @{ maliburoad_action = "agent_curation_run" }
  note = "Requires API deploy with agent_curation_run handler. Kill switch via AGENT-CURATION-FLAGS.json"
}
$outPath = Join-Path (Split-Path $PSScriptRoot -Parent) "infra\green\LATEST-AGENT-CURATION-SCHEDULE.json"
$out | ConvertTo-Json -Depth 5 | Set-Content $outPath -Encoding utf8
Write-Host "Installed schedule → $outPath"
Write-Host "Rule $RuleName $Schedule → $FunctionName"
