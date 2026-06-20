param(
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1"
)
# PR-1b-f — PlaceWorkflow Step Functions on green (maliburoad-place-workflow)
$ErrorActionPreference = "Stop"

$Prefix = "maliburoad"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$StateMachineName = "$Prefix-place-workflow"
$ApiLambdaName = "$Prefix-api"
$SfnRoleName = "$Prefix-place-sfn-role"

Write-Host "Deploying PlaceWorkflow to green $GreenAccount ($Region)"

$creds = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "place-workflow-deploy" `
    --profile markland-deploy `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region

$ApiArn = (aws lambda get-function --function-name $ApiLambdaName --region $Region --query Configuration.FunctionArn --output text).Trim()
Write-Host "API Lambda: $ApiArn"

$SfnTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"states.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$roleExists = aws iam get-role --role-name $SfnRoleName 2>$null
if (-not $roleExists) {
    aws iam create-role --role-name $SfnRoleName --assume-role-policy-document $SfnTrust --tags Key=Project,Value=maliburoad | Out-Null
    Start-Sleep -Seconds 5
}
$SfnPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "lambda:InvokeFunction",
    "Resource": "$ApiArn"
  }]
}
"@
aws iam put-role-policy --role-name $SfnRoleName --policy-name "${Prefix}-place-sfn" --policy-document $SfnPolicy | Out-Null
$SfnRoleArn = (aws iam get-role --role-name $SfnRoleName --query Role.Arn --output text).Trim()

$Definition = @{
    Comment = "Malibu Road PR-1b-f — sequential HITL placement per channel"
    StartAt = "PlaceChannels"
    States = @{
        PlaceChannels = @{
            Type = "Map"
            ItemsPath = "$.channels"
            MaxConcurrency = 1
            Parameters = @{
                "bundle_id.$" = "$.bundle_id"
                "channel_id.$" = "$$.Map.Item.Value"
            }
            Iterator = @{
                StartAt = "PlaceOneChannel"
                States = @{
                    PlaceOneChannel = @{
                        Type = "Task"
                        Resource = "arn:aws:states:::lambda:invoke"
                        Parameters = @{
                            FunctionName = $ApiArn
                            Payload = @{
                                maliburoad_action = "place_channel"
                                "bundle_id.$" = "$.bundle_id"
                                "channel_id.$" = "$.channel_id"
                            }
                        }
                        OutputPath = "$.Payload"
                        End = $true
                    }
                }
            }
            ResultPath = "$.channel_results"
            Next = "FinalizePlacement"
        }
        FinalizePlacement = @{
            Type = "Task"
            Resource = "arn:aws:states:::lambda:invoke"
            Parameters = @{
                FunctionName = $ApiArn
                Payload = @{
                    maliburoad_action = "finalize_placement"
                    "bundle_id.$" = "$.bundle_id"
                }
            }
            OutputPath = "$.Payload"
            End = $true
        }
    }
} | ConvertTo-Json -Depth 12 -Compress

$smArn = "arn:aws:states:${Region}:${GreenAccount}:stateMachine:${StateMachineName}"
$smExists = aws stepfunctions describe-state-machine --state-machine-arn $smArn --region $Region 2>$null
if (-not $smExists) {
    aws stepfunctions create-state-machine `
        --name $StateMachineName `
        --definition $Definition `
        --role-arn $SfnRoleArn `
        --tags key=Project,value=maliburoad `
        --region $Region | Out-Null
} else {
    aws stepfunctions update-state-machine --state-machine-arn $smArn --definition $Definition --role-arn $SfnRoleArn --region $Region | Out-Null
}

$current = aws lambda get-function-configuration --function-name $ApiLambdaName --region $Region --output json | ConvertFrom-Json
$vars = @{}
if ($current.Environment.Variables) {
    $current.Environment.Variables.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
}
$vars["PLACE_WORKFLOW_MODE"] = "sfn"
$vars["PLACE_WORKFLOW_ARN"] = $smArn
$vars["PLACE_WORKFLOW_LAMBDA_ARN"] = $ApiArn
$envPairs = ($vars.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ","
aws lambda update-function-configuration `
    --function-name $ApiLambdaName `
    --environment "Variables={$envPairs}" `
    --region $Region | Out-Null

$pointer = @{
    updated_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    green_account = $GreenAccount
    state_machine = $StateMachineName
    state_machine_arn = $smArn
    api_lambda = $ApiLambdaName
    mode = "sfn"
} | ConvertTo-Json -Depth 4
$pointerPath = Join-Path $RepoRoot "infra" "green" "LATEST-PLACE-WORKFLOW.json"
$pointer | Set-Content -Path $pointerPath -Encoding utf8

Write-Host "PlaceWorkflow deployed: $smArn"
Write-Host "Pointer: infra/green/LATEST-PLACE-WORKFLOW.json"
Write-Host "Next: pwsh scripts/deploy-api-lambda-only.ps1 (with green creds) if API code changed"