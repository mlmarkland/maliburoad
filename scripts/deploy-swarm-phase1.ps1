# Deploy Malibu Road swarm Phase 1 (green account only).
param(
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$GreenAccount = "371397508650"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Region = "us-east-1"
$Prefix = "maliburoad"
$RoleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"

if ($Profile) { $env:AWS_PROFILE = $Profile }

Write-Host "Assuming $RoleArn for swarm deploy..."
$creds = aws sts assume-role --role-arn $RoleArn --role-session-name "malibu-swarm-deploy" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$Account = (aws sts get-caller-identity --query Account --output text).Trim()
if ($Account -ne $GreenAccount) { throw "Expected green account $GreenAccount, got $Account" }

$SwarmRoleName = "$Prefix-swarm-role"
$SupervisorName = "$Prefix-swarm-supervisor"
$MissionsTable = "$Prefix-swarm-missions"
$WorkQueue = "$Prefix-swarm-work"
$DlqName = "$Prefix-swarm-work-dlq"
$StateMachineName = "$Prefix-swarm-mission"
$EventsTable = "$Prefix-events"
$BundlesTable = "$Prefix-placement-bundles"
$SourceBucket = "$Prefix-creatives-source-$GreenAccount"

# --- DynamoDB swarm missions ---
$exists = aws dynamodb describe-table --table-name $MissionsTable --region $Region 2>$null
if (-not $exists) {
    Write-Host "Creating DynamoDB table $MissionsTable..."
    aws dynamodb create-table `
        --table-name $MissionsTable `
        --attribute-definitions AttributeName=mission_id,AttributeType=S `
        --key-schema AttributeName=mission_id,KeyType=HASH `
        --billing-mode PAY_PER_REQUEST `
        --tags Key=Project,Value=maliburoad `
        --region $Region | Out-Null
    aws dynamodb wait table-exists --table-name $MissionsTable --region $Region
}

# --- SQS work queue + DLQ ---
$dlqUrl = aws sqs get-queue-url --queue-name $DlqName --region $Region --query QueueUrl --output text 2>$null
if (-not $dlqUrl) {
    Write-Host "Creating DLQ $DlqName..."
    $dlqUrl = (aws sqs create-queue --queue-name $DlqName --region $Region --query QueueUrl --output text).Trim()
}
$dlqArn = (aws sqs get-queue-attributes --queue-url $dlqUrl --attribute-names QueueArn --region $Region --query Attributes.QueueArn --output text).Trim()

$workUrl = aws sqs get-queue-url --queue-name $WorkQueue --region $Region --query QueueUrl --output text 2>$null
if (-not $workUrl) {
    Write-Host "Creating work queue $WorkQueue..."
    $attrFile = Join-Path $env:TEMP "maliburoad-swarm-sqs-attrs.json"
    $redrive = @{ deadLetterTargetArn = $dlqArn; maxReceiveCount = "3" } | ConvertTo-Json -Compress
    @{ RedrivePolicy = $redrive } | ConvertTo-Json | Set-Content -Path $attrFile -Encoding utf8
    $workUrl = (aws sqs create-queue --queue-name $WorkQueue --attributes "file://$attrFile" --region $Region --query QueueUrl --output text).Trim()
    Remove-Item $attrFile -Force -ErrorAction SilentlyContinue
}
$workArn = (aws sqs get-queue-attributes --queue-url $workUrl --attribute-names QueueArn --region $Region --query Attributes.QueueArn --output text).Trim()

# --- IAM role for swarm ---
$TrustPolicy = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$SfnTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"states.amazonaws.com"},"Action":"sts:AssumeRole"}]}'

$roleExists = aws iam get-role --role-name $SwarmRoleName 2>$null
if (-not $roleExists) {
    Write-Host "Creating IAM role $SwarmRoleName..."
    aws iam create-role --role-name $SwarmRoleName --assume-role-policy-document $TrustPolicy --tags Key=Project,Value=maliburoad | Out-Null
    aws iam attach-role-policy --role-name $SwarmRoleName --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
    Start-Sleep -Seconds 8
}

$SwarmPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:UpdateItem", "dynamodb:Scan"],
      "Resource": [
        "arn:aws:dynamodb:${Region}:${Account}:table/${MissionsTable}",
        "arn:aws:dynamodb:${Region}:${Account}:table/${BundlesTable}",
        "arn:aws:dynamodb:${Region}:${Account}:table/${EventsTable}"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::${SourceBucket}/swarm/*"
    },
    {
      "Effect": "Allow",
      "Action": ["sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"],
      "Resource": "${workArn}"
    },
    {
      "Effect": "Allow",
      "Action": ["bedrock:InvokeModel"],
      "Resource": "*"
    }
  ]
}
"@
aws iam put-role-policy --role-name $SwarmRoleName --policy-name "${Prefix}-swarm-access" --policy-document $SwarmPolicy
$SwarmRoleArn = (aws iam get-role --role-name $SwarmRoleName --query Role.Arn --output text).Trim()

# --- Package supervisor Lambda ---
Write-Host "Packaging swarm supervisor Lambda..."
$BuildDir = Join-Path $Root "deploy" "swarm-supervisor"
if (Test-Path $BuildDir) { Remove-Item $BuildDir -Recurse -Force }
New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null
Copy-Item (Join-Path $Root "services" "lambda" "swarm_supervisor" "handler.py") $BuildDir
Copy-Item (Join-Path $Root "services" "lambda" "lib" "*.py") $BuildDir
# Keep Lambda scan logic aligned with API canonical module.
Copy-Item (Join-Path $Root "services" "api" "app" "fan" "fan_job_scan.py") $BuildDir -Force

$ZipPath = Join-Path $Root "deploy" "maliburoad-swarm-supervisor.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $BuildDir "*") -DestinationPath $ZipPath -Force

$EnvVars = "SWARM_MISSIONS_TABLE=$MissionsTable,PLACEMENT_BUNDLES_TABLE=$BundlesTable,EVENTS_TABLE=$EventsTable,CREATIVE_SOURCE_BUCKET=$SourceBucket"
$lambdaExists = aws lambda get-function --function-name $SupervisorName --region $Region 2>$null
if (-not $lambdaExists) {
    Write-Host "Creating Lambda $SupervisorName..."
    aws lambda create-function `
        --function-name $SupervisorName `
        --runtime python3.12 `
        --role $SwarmRoleArn `
        --handler handler.handler `
        --zip-file "fileb://$ZipPath" `
        --timeout 120 `
        --memory-size 256 `
        --environment "Variables={$EnvVars}" `
        --tags Project=maliburoad `
        --region $Region | Out-Null
} else {
    Write-Host "Updating Lambda $SupervisorName..."
    aws lambda update-function-code --function-name $SupervisorName --zip-file "fileb://$ZipPath" --region $Region | Out-Null
    Start-Sleep -Seconds 3
    aws lambda update-function-configuration --function-name $SupervisorName --environment "Variables={$EnvVars}" --region $Region | Out-Null
}
$SupervisorArn = (aws lambda get-function --function-name $SupervisorName --region $Region --query Configuration.FunctionArn --output text).Trim()

# --- Step Functions state machine ---
$SfnRoleName = "$Prefix-swarm-sfn-role"
$sfnRoleExists = aws iam get-role --role-name $SfnRoleName 2>$null
if (-not $sfnRoleExists) {
    Write-Host "Creating Step Functions role $SfnRoleName..."
    aws iam create-role --role-name $SfnRoleName --assume-role-policy-document $SfnTrust --tags Key=Project,Value=maliburoad | Out-Null
    Start-Sleep -Seconds 5
}
$SfnPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "lambda:InvokeFunction",
    "Resource": "${SupervisorArn}"
  }]
}
"@
aws iam put-role-policy --role-name $SfnRoleName --policy-name "${Prefix}-swarm-sfn" --policy-document $SfnPolicy
$SfnRoleArn = (aws iam get-role --role-name $SfnRoleName --query Role.Arn --output text).Trim()

$Definition = @{
    Comment = "Malibu Road swarm Phase 1 — scout, craft, HITL bundle, measure"
    StartAt = "RunMission"
    States = @{
        RunMission = @{
            Type = "Task"
            Resource = $SupervisorArn
            Parameters = @{
                "segment.$" = "$.segment"
                step = "full"
            }
            End = $true
        }
    }
} | ConvertTo-Json -Depth 10 -Compress

$smArn = "arn:aws:states:${Region}:${Account}:stateMachine:${StateMachineName}"
$smExists = aws stepfunctions describe-state-machine --state-machine-arn $smArn --region $Region 2>$null
if (-not $smExists) {
    Write-Host "Creating state machine $StateMachineName..."
    aws stepfunctions create-state-machine `
        --name $StateMachineName `
        --definition $Definition `
        --role-arn $SfnRoleArn `
        --tags key=Project,value=maliburoad `
        --region $Region | Out-Null
} else {
    Write-Host "Updating state machine $StateMachineName..."
    aws stepfunctions update-state-machine --state-machine-arn $smArn --definition $Definition --role-arn $SfnRoleArn --region $Region | Out-Null
}

$pointer = @{
    updated_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    green_account = $GreenAccount
    resources = @{
        state_machine = $StateMachineName
        supervisor_lambda = $SupervisorName
        missions_table = $MissionsTable
        work_queue = $WorkQueue
        dlq = $DlqName
        swarm_role = $SwarmRoleName
    }
    smoke_command = "pwsh scripts/smoke-swarm-phase1.ps1"
} | ConvertTo-Json -Depth 5
$pointerPath = Join-Path $Root "infra" "green" "LATEST-SWARM-PHASE1.json"
$pointer | Set-Content -Path $pointerPath -Encoding utf8

Write-Host ""
Write-Host "Swarm Phase 1 deployed to green $Account"
Write-Host "  State machine: $StateMachineName"
Write-Host "  Supervisor:    $SupervisorName"
Write-Host "  Missions DDB:  $MissionsTable"
Write-Host "  Work queue:    $WorkQueue"
Write-Host "  Pointer:       infra/green/LATEST-SWARM-PHASE1.json"
Write-Host ""
Write-Host "Smoke: pwsh scripts/smoke-swarm-phase1.ps1"