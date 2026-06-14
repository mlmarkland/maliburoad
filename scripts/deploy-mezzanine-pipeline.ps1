# Deploy PR-11i cloud mezzanine pipeline (Fargate + MediaConvert + Step Functions)
param(
    [switch]$SkipImageBuild,
    [switch]$SkipLambda,
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path $PSScriptRoot -Parent
$Prefix = "maliburoad"
$Account = (aws sts get-caller-identity --query Account --output text).Trim()
$SourceBucket = "$Prefix-creatives-source-$Account"
$ClusterName = "$Prefix-mezzanine"
$DriveRepo = "$Prefix-drive-ingest"
$SceneRepo = "$Prefix-scene-detect"
$StateMachineName = "$Prefix-mezzanine-pipeline"
$CodeBuildProject = "$Prefix-mezzanine-images"

function Ensure-Role {
    param([string]$Name, [string]$TrustJson, [string[]]$ManagedPolicies = @(), [string]$InlinePolicy = "")
    $exists = aws iam get-role --role-name $Name 2>$null
    if (-not $exists) {
        aws iam create-role --role-name $Name --assume-role-policy-document $TrustJson --tags Key=Project,Value=maliburoad | Out-Null
    }
    foreach ($policy in $ManagedPolicies) {
        aws iam attach-role-policy --role-name $Name --policy-arn "arn:aws:iam::aws:policy/$policy" 2>$null | Out-Null
    }
    if ($InlinePolicy) {
        aws iam put-role-policy --role-name $Name --policy-name "${Name}-inline" --policy-document $InlinePolicy | Out-Null
    }
    return (aws iam get-role --role-name $Name --query Role.Arn --output text).Trim()
}

function Zip-Lambda {
    param([string]$SourceDir, [string]$ZipPath)
    if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
    Compress-Archive -Path (Join-Path $SourceDir "*") -DestinationPath $ZipPath -Force
}

function Ensure-Lambda {
    param(
        [string]$Name,
        [string]$ZipPath,
        [string]$Handler,
        [string]$RoleArn,
        [int]$Timeout = 300,
        [int]$Memory = 512
    )
    $exists = aws lambda get-function --function-name $Name --region $Region 2>$null
    if (-not $exists) {
        aws lambda create-function `
            --function-name $Name `
            --runtime python3.12 `
            --role $RoleArn `
            --handler $Handler `
            --zip-file "fileb://$ZipPath" `
            --timeout $Timeout `
            --memory-size $Memory `
            --tags Project=maliburoad `
            --region $Region | Out-Null
    } else {
        aws lambda update-function-code --function-name $Name --zip-file "fileb://$ZipPath" --region $Region | Out-Null
        Start-Sleep -Seconds 2
        aws lambda update-function-configuration `
            --function-name $Name `
            --handler $Handler `
            --timeout $Timeout `
            --memory-size $Memory `
            --region $Region | Out-Null
    }
    return (aws lambda get-function --function-name $Name --region $Region --query Configuration.FunctionArn --output text).Trim()
}

Write-Host "Deploying PR-11i mezzanine pipeline to account $Account ($Region)"

# --- ECR repositories ---
foreach ($repo in @($DriveRepo, $SceneRepo)) {
    $exists = aws ecr describe-repositories --repository-names $repo --region $Region 2>$null
    if (-not $exists) {
        Write-Host "Creating ECR repo $repo"
        aws ecr create-repository --repository-name $repo --image-scanning-configuration scanOnPush=true --region $Region | Out-Null
    }
}

# --- CodeBuild (Docker images via AWS; no local Docker) ---
$CbRoleName = "$Prefix-mezzanine-codebuild"
$CbTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"codebuild.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$CbPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["logs:CreateLogGroup","logs:CreateLogStream","logs:PutLogEvents"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["ecr:GetAuthorizationToken","ecr:BatchCheckLayerAvailability","ecr:PutImage","ecr:InitiateLayerUpload","ecr:UploadLayerPart","ecr:CompleteLayerUpload"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["s3:GetObject","s3:GetObjectVersion"], "Resource": ["arn:aws:s3:::$SourceBucket/_build/*"]}
  ]
}
"@
$CbRoleArn = Ensure-Role -Name $CbRoleName -TrustJson $CbTrust -InlinePolicy $CbPolicy

$CbExists = aws codebuild batch-get-projects --names $CodeBuildProject --region $Region --query "projects[0]" --output text 2>$null
if (-not $CbExists -or $CbExists -eq "None") {
    Write-Host "Creating CodeBuild project $CodeBuildProject"
    $Buildspec = (Get-Content (Join-Path $RepoRoot "infra\mezzanine-pipeline\buildspec-images.yml") -Raw) -replace "`r`n", "`n"
    $CbProjectFile = Join-Path $env:TEMP "maliburoad-codebuild-project.json"
    @{
        name = $CodeBuildProject
        source = @{
            type = "GITHUB"
            location = "https://github.com/mlmarkland/maliburoad.git"
            buildspec = $Buildspec
        }
        artifacts = @{ type = "NO_ARTIFACTS" }
        environment = @{
            type = "LINUX_CONTAINER"
            image = "aws/codebuild/amazonlinux2-x86_64-standard:5.0"
            computeType = "BUILD_GENERAL1_MEDIUM"
            privilegedMode = $true
            environmentVariables = @(
                @{ name = "AWS_ACCOUNT_ID"; value = "$Account"; type = "PLAINTEXT" }
            )
        }
        serviceRole = $CbRoleArn
    } | ConvertTo-Json -Depth 6 | Set-Content -Path $CbProjectFile -Encoding utf8
    aws codebuild create-project --cli-input-json "file://$CbProjectFile" --region $Region | Out-Null
}

if (-not $SkipImageBuild) {
    $stageDir = Join-Path $env:TEMP "maliburoad-docker-stage"
    if (Test-Path $stageDir) { Remove-Item $stageDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Join-Path $stageDir "docker") | Out-Null
    Copy-Item -Recurse (Join-Path $RepoRoot "docker\drive-ingest") (Join-Path $stageDir "docker\drive-ingest")
    Copy-Item -Recurse (Join-Path $RepoRoot "docker\scene-detect") (Join-Path $stageDir "docker\scene-detect")
    $zipPath = Join-Path $env:TEMP "maliburoad-docker-src.zip"
    if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
    Compress-Archive -Path (Join-Path $stageDir "*") -DestinationPath $zipPath -Force
    $dockerSrcKey = "_build/mezzanine-docker-src.zip"
    Write-Host "Uploading Docker source to s3://$SourceBucket/$dockerSrcKey"
    aws s3 cp $zipPath "s3://$SourceBucket/$dockerSrcKey" --region $Region | Out-Null

    $BuildspecPath = Join-Path $env:TEMP "maliburoad-buildspec-images.yml"
    (Get-Content (Join-Path $RepoRoot "infra\mezzanine-pipeline\buildspec-images.yml") -Raw) -replace "`r`n", "`n" |
        Set-Content -Path $BuildspecPath -NoNewline

    Write-Host "Starting CodeBuild image build from S3 (may take several minutes)..."
    $buildId = (aws codebuild start-build `
        --project-name $CodeBuildProject `
        --source-type-override S3 `
        --source-location-override "$SourceBucket/$dockerSrcKey" `
        --buildspec-override "file://$BuildspecPath" `
        --region $Region `
        --query build.id `
        --output text).Trim()
    Write-Host "CodeBuild id: $buildId"
    do {
        Start-Sleep -Seconds 20
        $status = (aws codebuild batch-get-builds --ids $buildId --region $Region --query "builds[0].buildStatus" --output text).Trim()
        Write-Host "  build status: $status"
    } while ($status -in @("IN_PROGRESS", "QUEUED"))
    if ($status -ne "SUCCEEDED") {
        throw "CodeBuild failed with status $status"
    }
}

$DriveImage = "$Account.dkr.ecr.$Region.amazonaws.com/${DriveRepo}:latest"
$SceneImage = "$Account.dkr.ecr.$Region.amazonaws.com/${SceneRepo}:latest"

# --- Networking (default VPC) ---
$VpcId = (aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text --region $Region).Trim()
$SubnetIds = (aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VpcId" "Name=default-for-az,Values=true" --query "Subnets[*].SubnetId" --output text --region $Region).Trim() -split "\s+"
$SubnetJson = ($SubnetIds | ForEach-Object { "`"$_`"" }) -join ","
$SubnetJson = "[$SubnetJson]"

$SgName = "$Prefix-mezzanine-fargate"
$SgId = (aws ec2 describe-security-groups --filters "Name=group-name,Values=$SgName" "Name=vpc-id,Values=$VpcId" --query "SecurityGroups[0].GroupId" --output text --region $Region 2>$null).Trim()
if (-not $SgId -or $SgId -eq "None") {
    $SgId = (aws ec2 create-security-group --group-name $SgName --description "Malibu Road mezzanine Fargate egress" --vpc-id $VpcId --region $Region --query GroupId --output text).Trim()
    aws ec2 authorize-security-group-egress --group-id $SgId --protocol -1 --cidr 0.0.0.0/0 --region $Region 2>$null | Out-Null
}

# --- IAM roles ---
$EcsExecTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$EcsExecArn = Ensure-Role -Name "$Prefix-mezzanine-ecs-exec" -TrustJson $EcsExecTrust -ManagedPolicies @("service-role/AmazonECSTaskExecutionRolePolicy")

$S3Policy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:GetObject","s3:PutObject","s3:ListBucket","s3:HeadObject"], "Resource": ["arn:aws:s3:::$SourceBucket","arn:aws:s3:::$SourceBucket/*"]}
  ]
}
"@
$EcsTaskArn = Ensure-Role -Name "$Prefix-mezzanine-ecs-task" -TrustJson $EcsExecTrust -InlinePolicy $S3Policy

$McTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"mediaconvert.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$McRoleArn = Ensure-Role -Name "$Prefix-mediaconvert" -TrustJson $McTrust -InlinePolicy $S3Policy

$LambdaTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$McLambdaPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["logs:CreateLogGroup","logs:CreateLogStream","logs:PutLogEvents"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["iam:PassRole"], "Resource": "$McRoleArn"},
    {"Effect": "Allow", "Action": ["mediaconvert:*"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["s3:GetObject","s3:PutObject","s3:ListBucket"], "Resource": ["arn:aws:s3:::$SourceBucket","arn:aws:s3:::$SourceBucket/*"]}
  ]
}
"@
$McLambdaRoleArn = Ensure-Role -Name "$Prefix-mezzanine-mc-lambda" -TrustJson $LambdaTrust -InlinePolicy $McLambdaPolicy

$CatLambdaRoleArn = Ensure-Role -Name "$Prefix-mezzanine-catalog-lambda" -TrustJson $LambdaTrust -InlinePolicy $S3Policy

# --- Lambdas ---
$DeployDir = Join-Path $RepoRoot "deploy\mezzanine-lambda"
New-Item -ItemType Directory -Force -Path $DeployDir | Out-Null

if (-not $SkipLambda) {
    Write-Host "Packaging Lambda functions..."
    $McZip = Join-Path $DeployDir "mediaconvert.zip"
    $CatZip = Join-Path $DeployDir "catalog.zip"
    $McSrc = Join-Path $RepoRoot "services\lambda\mezzanine_mediaconvert"
    $CatSrc = Join-Path $RepoRoot "services\lambda\mezzanine_catalog_refresh"
    pip install boto3 -t $McSrc --quiet --upgrade 2>$null
    pip install boto3 -t $CatSrc --quiet --upgrade 2>$null
    Zip-Lambda -SourceDir $McSrc -ZipPath $McZip
    Zip-Lambda -SourceDir $CatSrc -ZipPath $CatZip

    $McLambdaArn = Ensure-Lambda -Name "$Prefix-mezzanine-mediaconvert" -ZipPath $McZip -Handler "handler.handler" -RoleArn $McLambdaRoleArn -Timeout 900 -Memory 512
    $CatLambdaArn = Ensure-Lambda -Name "$Prefix-mezzanine-catalog-refresh" -ZipPath $CatZip -Handler "handler.handler" -RoleArn $CatLambdaRoleArn -Timeout 120 -Memory 256
} else {
    $McLambdaArn = (aws lambda get-function --function-name "$Prefix-mezzanine-mediaconvert" --region $Region --query Configuration.FunctionArn --output text).Trim()
    $CatLambdaArn = (aws lambda get-function --function-name "$Prefix-mezzanine-catalog-refresh" --region $Region --query Configuration.FunctionArn --output text).Trim()
}

# --- ECS cluster + task definitions ---
$ClusterExists = aws ecs describe-clusters --clusters $ClusterName --region $Region --query "clusters[?status=='ACTIVE'].clusterArn" --output text
if (-not $ClusterExists) {
    aws ecs create-cluster --cluster-name $ClusterName --tags key=Project,value=maliburoad --region $Region | Out-Null
}
$ClusterArn = (aws ecs describe-clusters --clusters $ClusterName --region $Region --query "clusters[0].clusterArn" --output text).Trim()

$DriveTaskDef = @{
    family = "$Prefix-drive-ingest"
    networkMode = "awsvpc"
    requiresCompatibilities = @("FARGATE")
    cpu = "2048"
    memory = "4096"
    ephemeralStorage = @{ sizeInGiB = 30 }
    executionRoleArn = $EcsExecArn
    taskRoleArn = $EcsTaskArn
    containerDefinitions = @(
        @{
            name = "drive-ingest"
            image = $DriveImage
            essential = $true
            logConfiguration = @{
                logDriver = "awslogs"
                options = @{
                    "awslogs-group" = "/maliburoad/mezzanine"
                    "awslogs-region" = $Region
                    "awslogs-stream-prefix" = "drive-ingest"
                }
            }
        }
    )
} | ConvertTo-Json -Depth 10 -Compress

$SceneTaskDef = @{
    family = "$Prefix-scene-detect"
    networkMode = "awsvpc"
    requiresCompatibilities = @("FARGATE")
    cpu = "4096"
    memory = "8192"
    ephemeralStorage = @{ sizeInGiB = 50 }
    executionRoleArn = $EcsExecArn
    taskRoleArn = $EcsTaskArn
    containerDefinitions = @(
        @{
            name = "scene-detect"
            image = $SceneImage
            essential = $true
            logConfiguration = @{
                logDriver = "awslogs"
                options = @{
                    "awslogs-group" = "/maliburoad/mezzanine"
                    "awslogs-region" = $Region
                    "awslogs-stream-prefix" = "scene-detect"
                }
            }
        }
    )
} | ConvertTo-Json -Depth 10 -Compress

$LogGroup = "/maliburoad/mezzanine"
aws logs create-log-group --log-group-name $LogGroup --region $Region 2>$null | Out-Null

$DriveTaskFile = Join-Path $env:TEMP "maliburoad-drive-task.json"
$SceneTaskFile = Join-Path $env:TEMP "maliburoad-scene-task.json"
Set-Content -Path $DriveTaskFile -Value $DriveTaskDef -Encoding utf8
Set-Content -Path $SceneTaskFile -Value $SceneTaskDef -Encoding utf8

$DriveTaskArn = (aws ecs register-task-definition --cli-input-json "file://$DriveTaskFile" --region $Region --query "taskDefinition.taskDefinitionArn" --output text).Trim()
$SceneTaskArn = (aws ecs register-task-definition --cli-input-json "file://$SceneTaskFile" --region $Region --query "taskDefinition.taskDefinitionArn" --output text).Trim()

# --- Step Functions ---
$SfTrust = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"states.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$SfPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["ecs:RunTask","ecs:StopTask","ecs:DescribeTasks"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["iam:PassRole"], "Resource": ["$EcsExecArn","$EcsTaskArn"]},
    {"Effect": "Allow", "Action": ["lambda:InvokeFunction"], "Resource": ["$McLambdaArn","$CatLambdaArn"]},
    {"Effect": "Allow", "Action": ["events:PutTargets","events:PutRule","events:DescribeRule"], "Resource": "*"}
  ]
}
"@
$SfRoleArn = Ensure-Role -Name "$Prefix-mezzanine-sfn" -TrustJson $SfTrust -InlinePolicy $SfPolicy

$AslTemplate = Get-Content (Join-Path $RepoRoot "infra\mezzanine-pipeline\step-functions.asl.json") -Raw
$Asl = $AslTemplate `
    -replace '\$\{ECS_CLUSTER_ARN\}', $ClusterArn `
    -replace '\$\{DRIVE_INGEST_TASK_DEF\}', "$Prefix-drive-ingest" `
    -replace '\$\{SCENE_DETECT_TASK_DEF\}', "$Prefix-scene-detect" `
    -replace '\$\{SUBNET_IDS_JSON\}', $SubnetJson `
    -replace '\$\{SECURITY_GROUP_ID\}', $SgId `
    -replace '\$\{MEDIACONVERT_LAMBDA_ARN\}', $McLambdaArn `
    -replace '\$\{CATALOG_REFRESH_LAMBDA_ARN\}', $CatLambdaArn `
    -replace '\$\{MEDIACONVERT_ROLE_ARN\}', $McRoleArn

$AslFile = Join-Path $env:TEMP "maliburoad-mezzanine.asl.json"
Set-Content -Path $AslFile -Value $Asl -Encoding utf8

$SmExists = aws stepfunctions describe-state-machine --state-machine-arn "arn:aws:states:${Region}:${Account}:stateMachine:${StateMachineName}" --region $Region 2>$null
if ($SmExists) {
    aws stepfunctions update-state-machine `
        --state-machine-arn "arn:aws:states:${Region}:${Account}:stateMachine:${StateMachineName}" `
        --definition "file://$AslFile" `
        --role-arn $SfRoleArn `
        --region $Region | Out-Null
} else {
    aws stepfunctions create-state-machine `
        --name $StateMachineName `
        --definition "file://$AslFile" `
        --role-arn $SfRoleArn `
        --tags key=Project,value=maliburoad `
        --region $Region | Out-Null
}
$StateMachineArn = "arn:aws:states:${Region}:${Account}:stateMachine:${StateMachineName}"

# --- Status blob ---
$StatusPath = Join-Path $RepoRoot "infra\mezzanine-pipeline\LATEST-DEPLOY.json"
@{
    deployedAt = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    stateMachineArn = $StateMachineArn
    clusterArn = $ClusterArn
    sourceBucket = $SourceBucket
    driveImage = $DriveImage
    sceneImage = $SceneImage
    mediaconvertRoleArn = $McRoleArn
    subnetIds = $SubnetIds
    securityGroupId = $SgId
} | ConvertTo-Json -Depth 4 | Set-Content -Path $StatusPath -Encoding utf8

Write-Host ""
Write-Host "PR-11i pipeline deployed."
Write-Host "  State machine: $StateMachineArn"
Write-Host "  Source bucket: $SourceBucket"
Write-Host "  Next: pwsh scripts/start-cloud-mezzanine.ps1"