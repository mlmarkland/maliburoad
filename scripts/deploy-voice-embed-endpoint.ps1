# Deploy maliburoad-voice-embed SageMaker endpoint (SpeechBrain ECAPA).
# CLOUD-ONLY Docker: CodeBuild builds+pushes image (no local Docker).
# Prerequisites: markland-deploy → green OrganizationAccountAccessRole.
# COST: ml.m5.xlarge ~$0.23/hr if left warm — delete endpoint when idle.
param(
    [string]$Profile = "markland-deploy",
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$EndpointName = "maliburoad-voice-embed",
    [string]$InstanceType = "ml.m5.xlarge",
    [string]$SourceBucket = "maliburoad-creatives-source-371397508650",
    [switch]$SkipBuild,
    [switch]$SkipEndpoint,
    [switch]$DryRun,
    [switch]$DeleteEndpoint
)
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Ctx = Join-Path $Root "infra\sagemaker\voice-embed"
$Repo = "maliburoad-voice-embed"
$ImageTag = "latest"
$CodeBuildProject = "maliburoad-voice-embed-images"
$CbRoleName = "maliburoad-voice-embed-codebuild"

Write-Host "== Assume green $GreenAccount ==" -ForegroundColor Cyan
foreach ($n in @("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE", "AWS_DEFAULT_PROFILE")) {
    Remove-Item "Env:$n" -ErrorAction SilentlyContinue
}
$env:AWS_DEFAULT_REGION = $Region

$assume = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "voice-embed-deploy" `
    --profile $Profile `
    --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $assume.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $assume.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $assume.Credentials.SessionToken

$EcrUri = "${GreenAccount}.dkr.ecr.${Region}.amazonaws.com/${Repo}:${ImageTag}"

if ($DeleteEndpoint) {
    Write-Host "Deleting endpoint $EndpointName (stops billing)" -ForegroundColor Yellow
    aws sagemaker delete-endpoint --endpoint-name $EndpointName --region $Region 2>$null
    Write-Host "Delete requested. Endpoint config/model retained for redeploy."
    exit 0
}

# --- CodeBuild path (no local Docker) ---
if (-not $SkipBuild) {
    Write-Host "== Ensure ECR repo ==" -ForegroundColor Cyan
    aws ecr describe-repositories --repository-names $Repo --region $Region 2>$null
    if ($LASTEXITCODE -ne 0) {
        aws ecr create-repository --repository-name $Repo --region $Region | Out-Null
    }

    Write-Host "== Ensure CodeBuild role + project ==" -ForegroundColor Cyan
    $CbTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"codebuild.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
    $CbPolicyObj = @{
        Version = "2012-10-17"
        Statement = @(
            @{
                Effect = "Allow"
                Action = @("logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents")
                Resource = "*"
            },
            @{
                Effect = "Allow"
                Action = @(
                    "ecr:GetAuthorizationToken",
                    "ecr:BatchCheckLayerAvailability",
                    "ecr:GetDownloadUrlForLayer",
                    "ecr:BatchGetImage",
                    "ecr:PutImage",
                    "ecr:InitiateLayerUpload",
                    "ecr:UploadLayerPart",
                    "ecr:CompleteLayerUpload",
                    "ecr:CreateRepository",
                    "ecr:DescribeRepositories"
                )
                Resource = "*"
            },
            @{
                Effect = "Allow"
                Action = @("s3:GetObject", "s3:GetObjectVersion", "s3:PutObject", "s3:ListBucket")
                Resource = @(
                    "arn:aws:s3:::${SourceBucket}",
                    "arn:aws:s3:::${SourceBucket}/_build/*"
                )
            }
        )
    }
    $CbPolicy = $CbPolicyObj | ConvertTo-Json -Depth 8 -Compress
    $trustPath = Join-Path $env:TEMP "ve-cb-trust.json"
    $polPath = Join-Path $env:TEMP "ve-cb-pol.json"
    Set-Content $trustPath $CbTrust -Encoding utf8
    Set-Content $polPath $CbPolicy -Encoding utf8

    aws iam get-role --role-name $CbRoleName 2>$null
    if ($LASTEXITCODE -ne 0) {
        aws iam create-role --role-name $CbRoleName --assume-role-policy-document "file://$trustPath" | Out-Null
        Start-Sleep -Seconds 8
    }
    aws iam put-role-policy --role-name $CbRoleName --policy-name voice-embed-codebuild-inline --policy-document "file://$polPath"
    $CbRoleArn = "arn:aws:iam::${GreenAccount}:role/${CbRoleName}"

    $CbExists = aws codebuild batch-get-projects --names $CodeBuildProject --region $Region --query "projects[0].name" --output text 2>$null
    if (-not $CbExists -or $CbExists -eq "None" -or $LASTEXITCODE -ne 0) {
        Write-Host "Creating CodeBuild project $CodeBuildProject"
        $BuildspecInline = (Get-Content (Join-Path $Ctx "buildspec.yml") -Raw) -replace "`r`n", "`n"
        $CbProjectFile = Join-Path $env:TEMP "maliburoad-voice-embed-cb.json"
        @{
            name = $CodeBuildProject
            source = @{
                type = "NO_SOURCE"
                buildspec = $BuildspecInline
            }
            artifacts = @{ type = "NO_ARTIFACTS" }
            environment = @{
                type = "LINUX_CONTAINER"
                image = "aws/codebuild/amazonlinux2-x86_64-standard:5.0"
                computeType = "BUILD_GENERAL1_LARGE"
                privilegedMode = $true
                environmentVariables = @(
                    @{ name = "AWS_DEFAULT_REGION"; value = $Region; type = "PLAINTEXT" }
                    @{ name = "IMAGE_REPO"; value = $Repo; type = "PLAINTEXT" }
                    @{ name = "IMAGE_TAG"; value = $ImageTag; type = "PLAINTEXT" }
                )
            }
            serviceRole = $CbRoleArn
            timeoutInMinutes = 90
        } | ConvertTo-Json -Depth 8 | Set-Content -Path $CbProjectFile -Encoding utf8
        aws codebuild create-project --cli-input-json "file://$CbProjectFile" --region $Region | Out-Null
    }

    # Stage source zip: Dockerfile + inference.py + buildspec
    $stageDir = Join-Path $env:TEMP "maliburoad-voice-embed-stage"
    if (Test-Path $stageDir) { Remove-Item $stageDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $stageDir | Out-Null
    Copy-Item (Join-Path $Ctx "Dockerfile") $stageDir
    Copy-Item (Join-Path $Ctx "inference.py") $stageDir
    Copy-Item (Join-Path $Ctx "buildspec.yml") $stageDir
    $zipPath = Join-Path $env:TEMP "maliburoad-voice-embed-src.zip"
    if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
    Compress-Archive -Path (Join-Path $stageDir "*") -DestinationPath $zipPath -Force
    $srcKey = "_build/voice-embed-docker-src.zip"
    Write-Host "Uploading source to s3://$SourceBucket/$srcKey"
    if ($DryRun) {
        Write-Host "DryRun: would upload zip and start CodeBuild → $EcrUri"
        exit 0
    }
    aws s3 cp $zipPath "s3://$SourceBucket/$srcKey" --region $Region | Out-Null

    $BuildspecPath = Join-Path $env:TEMP "maliburoad-voice-embed-buildspec.yml"
    (Get-Content (Join-Path $Ctx "buildspec.yml") -Raw) -replace "`r`n", "`n" |
        Set-Content -Path $BuildspecPath -NoNewline

    Write-Host "Starting CodeBuild (first ECAPA build can take 15–40 min)…" -ForegroundColor Cyan
    $buildId = (aws codebuild start-build `
        --project-name $CodeBuildProject `
        --source-type-override S3 `
        --source-location-override "$SourceBucket/$srcKey" `
        --buildspec-override "file://$BuildspecPath" `
        --region $Region `
        --query build.id `
        --output text).Trim()
    Write-Host "CodeBuild id: $buildId"
    do {
        Start-Sleep -Seconds 25
        $status = (aws codebuild batch-get-builds --ids $buildId --region $Region --query "builds[0].buildStatus" --output text).Trim()
        Write-Host "  build status: $status"
    } while ($status -in @("IN_PROGRESS", "QUEUED"))
    if ($status -ne "SUCCEEDED") {
        $phases = aws codebuild batch-get-builds --ids $buildId --region $Region --query "builds[0].phases[?phaseStatus=='FAILED']" --output json
        Write-Host $phases
        throw "CodeBuild failed with status $status (id=$buildId)"
    }
    Write-Host "Image pushed: $EcrUri" -ForegroundColor Green
}

if ($SkipEndpoint) {
    Write-Host "SkipEndpoint: image only. Wire later without -SkipEndpoint."
    @{ image = $EcrUri; endpoint = $null; note = "image only" } | ConvertTo-Json |
        Set-Content (Join-Path $Root "infra\green\LATEST-VOICE-EMBED-ENDPOINT.json") -Encoding utf8
    exit 0
}

# --- SageMaker model + endpoint ---
$RoleName = "maliburoad-sagemaker-voice-embed"
$RoleArn = "arn:aws:iam::${GreenAccount}:role/${RoleName}"
$trust = @'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "sagemaker.amazonaws.com" },
    "Action": "sts:AssumeRole"
  }]
}
'@
$trustPath = Join-Path $env:TEMP "sm-trust.json"
Set-Content $trustPath $trust -Encoding utf8
aws iam get-role --role-name $RoleName 2>$null
if ($LASTEXITCODE -ne 0) {
    aws iam create-role --role-name $RoleName --assume-role-policy-document "file://$trustPath" | Out-Null
    aws iam attach-role-policy --role-name $RoleName --policy-arn arn:aws:iam::aws:policy/AmazonSageMakerFullAccess
    $smPol = @{
        Version = "2012-10-17"
        Statement = @(
            @{
                Effect = "Allow"
                Action = @("ecr:GetAuthorizationToken", "ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage")
                Resource = "*"
            },
            @{
                Effect = "Allow"
                Action = @("s3:GetObject", "s3:PutObject", "s3:ListBucket")
                Resource = @(
                    "arn:aws:s3:::maliburoad-creatives-source-${GreenAccount}",
                    "arn:aws:s3:::maliburoad-creatives-source-${GreenAccount}/*"
                )
            },
            @{
                Effect = "Allow"
                Action = @("cloudwatch:PutMetricData", "logs:CreateLogStream", "logs:PutLogEvents", "logs:CreateLogGroup")
                Resource = "*"
            }
        )
    } | ConvertTo-Json -Depth 8 -Compress
    $polPath = Join-Path $env:TEMP "sm-voice-pol.json"
    Set-Content $polPath $smPol -Encoding utf8
    aws iam put-role-policy --role-name $RoleName --policy-name sagemaker-voice-embed-inline --policy-document "file://$polPath"
    Write-Host "Created role $RoleArn — wait 12s for propagation"
    Start-Sleep -Seconds 12
}

if ($DryRun) {
    Write-Host "DryRun: would create model/endpoint $EndpointName from $EcrUri"
    exit 0
}

$ModelName = "${EndpointName}-model"
$ConfigName = "${EndpointName}-config"
$ts = Get-Date -Format "yyyyMMddHHmmss"

$ep = aws sagemaker describe-endpoint --endpoint-name $EndpointName --region $Region 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "Endpoint exists — delete to recreate (downtime)"
    aws sagemaker delete-endpoint --endpoint-name $EndpointName --region $Region
    aws sagemaker wait endpoint-deleted --endpoint-name $EndpointName --region $Region
}

# Pass SAGEMAKER_PROGRAM so PyTorch DLC uses our inference.py (not default .pt loader)
$containerEnv = "SAGEMAKER_PROGRAM=inference.py,SAGEMAKER_SUBMIT_DIRECTORY=/opt/ml/code,SAGEMAKER_CONTAINER_LOG_LEVEL=20"
aws sagemaker create-model `
    --model-name "${ModelName}-${ts}" `
    --primary-container "Image=$EcrUri,Mode=SingleModel,Environment={$containerEnv}" `
    --execution-role-arn $RoleArn `
    --region $Region | Out-Null

aws sagemaker create-endpoint-config `
    --endpoint-config-name "${ConfigName}-${ts}" `
    --production-variants "VariantName=AllTraffic,ModelName=${ModelName}-${ts},InitialInstanceCount=1,InstanceType=$InstanceType,InitialVariantWeight=1.0" `
    --region $Region | Out-Null

aws sagemaker create-endpoint `
    --endpoint-name $EndpointName `
    --endpoint-config-name "${ConfigName}-${ts}" `
    --region $Region | Out-Null

Write-Host "Creating endpoint $EndpointName (10–20 min)…"
aws sagemaker wait endpoint-in-service --endpoint-name $EndpointName --region $Region
Write-Host "Endpoint InService." -ForegroundColor Green

# Wire Lambda env
$cfg = aws lambda get-function-configuration --function-name maliburoad-api --region $Region --output json | ConvertFrom-Json
$vars = @{}
if ($cfg.Environment.Variables) {
    $cfg.Environment.Variables.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
}
$vars["VOICE_EMBED_ENDPOINT"] = $EndpointName
$envPath = Join-Path $env:TEMP "api-voice-env.json"
(@{ Variables = $vars } | ConvertTo-Json -Depth 5 -Compress) | Set-Content $envPath -Encoding utf8
aws lambda update-function-configuration --function-name maliburoad-api --environment "file://$envPath" --region $Region | Out-Null

# Ensure invoke policy on API role (idempotent)
$GreenPolicyFile = Join-Path $Root "infra\iam\maliburoad-lambda-avn-galaxy.json"
if (Test-Path $GreenPolicyFile) {
    aws iam put-role-policy `
        --role-name maliburoad-lambda-role `
        --policy-name maliburoad-avn-galaxy-corporate-ops `
        --policy-document "file://$GreenPolicyFile" `
        --region $Region 2>$null
}

$out = @{
    endpoint = $EndpointName
    image = $EcrUri
    instance = $InstanceType
    voice_embed_endpoint_env = $EndpointName
    build = "codebuild"
    cost_note = "Stop billing: pwsh scripts/deploy-voice-embed-endpoint.ps1 -DeleteEndpoint -SkipBuild"
    completed_at = (Get-Date).ToUniversalTime().ToString("o")
}
$out | ConvertTo-Json | Set-Content (Join-Path $Root "infra\green\LATEST-VOICE-EMBED-ENDPOINT.json") -Encoding utf8
Write-Host ($out | ConvertTo-Json)
Write-Host "Done. Interim PCM embed remains fallback if endpoint deleted."
