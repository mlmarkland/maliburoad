# Malibu Road Phase 0 AWS deploy (maliburoad-* only)
# Requires: aws cli, python 3.12+, npm

$ErrorActionPreference = "Stop"
$Region = "us-east-1"
$Account = (aws sts get-caller-identity --query Account --output text).Trim()
$Prefix = "maliburoad"
$HubBucket = "$Prefix-hub-static-$Account"
$OpsBucket = "$Prefix-ops-static-$Account"
$OpsDomain = "ops.montgomerymarkland.com"
$SourceBucket = "$Prefix-creatives-source-$Account"
$DerivedBucket = "$Prefix-creatives-derived-$Account"
$EventsTable = "$Prefix-events"
$CreativeJobsTable = "$Prefix-creative-jobs"
$PlacementBundlesTable = "$Prefix-placement-bundles"
$FanJobsTable = "$Prefix-fan-jobs"
$FanDerivedBucket = "$Prefix-fan-derived-$Account"
$LambdaName = "$Prefix-api"
$FanExtractLambdaName = "$Prefix-fan-extract"
$ApiName = "$Prefix-http-api"
$RoleName = "$Prefix-lambda-role"
$GreenStack = $env:MALIBUROAD_GREEN_STACK -eq "1"
$RepoRoot = Join-Path $PSScriptRoot ".."

Write-Host "Deploying Malibu Road to AWS account $Account ($Region)$(if ($GreenStack) { ' [GREEN parallel stack]' } else { '' })"

# --- DynamoDB ---
$TableExists = aws dynamodb describe-table --table-name $EventsTable --region $Region 2>$null
if (-not $TableExists) {
    Write-Host "Creating DynamoDB table $EventsTable..."
    aws dynamodb create-table `
        --table-name $EventsTable `
        --attribute-definitions AttributeName=event_id,AttributeType=S `
        --key-schema AttributeName=event_id,KeyType=HASH `
        --billing-mode PAY_PER_REQUEST `
        --tags Key=Project,Value=maliburoad `
        --region $Region | Out-Null
    aws dynamodb wait table-exists --table-name $EventsTable --region $Region
}

$CreativeTableExists = aws dynamodb describe-table --table-name $CreativeJobsTable --region $Region 2>$null
if (-not $CreativeTableExists) {
    Write-Host "Creating DynamoDB table $CreativeJobsTable..."
    aws dynamodb create-table `
        --table-name $CreativeJobsTable `
        --attribute-definitions AttributeName=job_id,AttributeType=S `
        --key-schema AttributeName=job_id,KeyType=HASH `
        --billing-mode PAY_PER_REQUEST `
        --tags Key=Project,Value=maliburoad `
        --region $Region | Out-Null
    aws dynamodb wait table-exists --table-name $CreativeJobsTable --region $Region
}

$BundlesTableExists = aws dynamodb describe-table --table-name $PlacementBundlesTable --region $Region 2>$null
if (-not $BundlesTableExists) {
    Write-Host "Creating DynamoDB table $PlacementBundlesTable..."
    aws dynamodb create-table `
        --table-name $PlacementBundlesTable `
        --attribute-definitions AttributeName=bundle_id,AttributeType=S `
        --key-schema AttributeName=bundle_id,KeyType=HASH `
        --billing-mode PAY_PER_REQUEST `
        --tags Key=Project,Value=maliburoad `
        --region $Region | Out-Null
    aws dynamodb wait table-exists --table-name $PlacementBundlesTable --region $Region
}

$FanTableExists = aws dynamodb describe-table --table-name $FanJobsTable --region $Region 2>$null
if (-not $FanTableExists) {
    Write-Host "Creating DynamoDB table $FanJobsTable..."
    aws dynamodb create-table `
        --table-name $FanJobsTable `
        --attribute-definitions AttributeName=fan_job_id,AttributeType=S `
        --key-schema AttributeName=fan_job_id,KeyType=HASH `
        --billing-mode PAY_PER_REQUEST `
        --tags Key=Project,Value=maliburoad `
        --region $Region | Out-Null
    aws dynamodb wait table-exists --table-name $FanJobsTable --region $Region
}

# --- IAM role for Lambda ---
$TrustPolicy = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
$RoleExists = aws iam get-role --role-name $RoleName 2>$null
if (-not $RoleExists) {
    Write-Host "Creating IAM role $RoleName..."
    aws iam create-role --role-name $RoleName --assume-role-policy-document $TrustPolicy --tags Key=Project,Value=maliburoad | Out-Null
    aws iam attach-role-policy --role-name $RoleName --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
    Start-Sleep -Seconds 10
}

$InlinePolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["dynamodb:PutItem", "dynamodb:Scan", "dynamodb:GetItem"],
      "Resource": [
        "arn:aws:dynamodb:${Region}:${Account}:table/${EventsTable}",
        "arn:aws:dynamodb:${Region}:${Account}:table/${CreativeJobsTable}",
        "arn:aws:dynamodb:${Region}:${Account}:table/${PlacementBundlesTable}",
        "arn:aws:dynamodb:${Region}:${Account}:table/${FanJobsTable}"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:HeadObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::${SourceBucket}",
        "arn:aws:s3:::${SourceBucket}/*",
        "arn:aws:s3:::${DerivedBucket}",
        "arn:aws:s3:::${DerivedBucket}/*",
        "arn:aws:s3:::${FanDerivedBucket}",
        "arn:aws:s3:::${FanDerivedBucket}/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["ses:SendEmail", "ses:SendRawEmail"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": ["lambda:InvokeFunction"],
      "Resource": [
        "arn:aws:lambda:${Region}:${Account}:function:${Prefix}-fan-extract",
        "arn:aws:lambda:${Region}:${Account}:function:${Prefix}-api"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:CreateSecret",
        "secretsmanager:PutSecretValue",
        "secretsmanager:GetSecretValue",
        "secretsmanager:DescribeSecret",
        "secretsmanager:DeleteSecret",
        "secretsmanager:TagResource"
      ],
      "Resource": [
        "arn:aws:secretsmanager:${Region}:${Account}:secret:${Prefix}/gen/*",
        "arn:aws:secretsmanager:${Region}:${Account}:secret:${Prefix}/placement/*",
        "arn:aws:secretsmanager:${Region}:${Account}:secret:${Prefix}-imagine*",
        "arn:aws:secretsmanager:${Region}:${Account}:secret:${Prefix}-kling*",
        "arn:aws:secretsmanager:${Region}:${Account}:secret:${Prefix}-luma*"
      ]
    }
  ]
}
"@
aws iam put-role-policy --role-name $RoleName --policy-name "${Prefix}-data-access" --policy-document $InlinePolicy

$RoleArn = (aws iam get-role --role-name $RoleName --query Role.Arn --output text).Trim()

# --- Package Lambda ---
Write-Host "Packaging Lambda..."
$BuildDir = Join-Path $PSScriptRoot ".." "deploy" "lambda"
if (Test-Path $BuildDir) { Remove-Item $BuildDir -Recurse -Force }
New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null

pip install -r (Join-Path $PSScriptRoot ".." "services" "api" "requirements-lambda.txt") `
    -t $BuildDir `
    --platform manylinux2014_x86_64 `
    --implementation cp `
    --python-version 3.12 `
    --only-binary=:all: `
    --upgrade `
    --quiet
Copy-Item -Recurse (Join-Path $PSScriptRoot ".." "services" "api" "app") $BuildDir
Copy-Item -Recurse (Join-Path $PSScriptRoot ".." "services" "api" "data") $BuildDir
Copy-Item (Join-Path $PSScriptRoot ".." "hub" "platforms.json") $BuildDir

$ZipPath = Join-Path $PSScriptRoot ".." "deploy" "maliburoad-api.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $BuildDir "*") -DestinationPath $ZipPath -Force

# --- Lambda function ---
$LambdaExists = aws lambda get-function --function-name $LambdaName --region $Region 2>$null
$EnvVars = "USE_DYNAMODB=true,EVENTS_TABLE=$EventsTable,CREATIVE_JOBS_TABLE=$CreativeJobsTable,PLACEMENT_BUNDLES_TABLE=$PlacementBundlesTable,FAN_JOBS_TABLE=$FanJobsTable,CREATIVE_SOURCE_BUCKET=$SourceBucket,CREATIVE_DERIVED_BUCKET=$DerivedBucket,FAN_DERIVED_BUCKET=$FanDerivedBucket,VALIDATE_SOURCE_ASSETS=true,PLACEMENT_MODE=stub,CANONICAL_URL=https://www.montgomerymarkland.com,API_PUBLIC_URL=https://api.montgomerymarkland.com,PLATFORMS_PATH=platforms.json,API_GATEWAY_STAGE=prod,FAN_DATA_DIR=data,FAN_RATE_LIMIT_PER_HOUR=50,FAN_EXTRACT_MODE=lambda,FAN_EXTRACT_LAMBDA=$FanExtractLambdaName,CORS_ORIGINS=https://www.montgomerymarkland.com;https://montgomerymarkland.com;https://ops.montgomerymarkland.com;http://localhost:3000;http://localhost:3001"
if (-not $LambdaExists) {
    Write-Host "Creating Lambda $LambdaName..."
    aws lambda create-function `
        --function-name $LambdaName `
        --runtime python3.12 `
        --role $RoleArn `
        --handler app.main.handler `
        --zip-file "fileb://$ZipPath" `
        --timeout 300 `
        --memory-size 512 `
        --environment "Variables={$EnvVars}" `
        --tags Project=maliburoad `
        --region $Region | Out-Null
} else {
    Write-Host "Updating Lambda $LambdaName..."
    aws lambda update-function-code --function-name $LambdaName --zip-file "fileb://$ZipPath" --region $Region | Out-Null
    Start-Sleep -Seconds 3
    $PreserveKeys = @(
        "PLACEMENT_MODE", "SES_FROM_EMAIL", "SES_REPLY_TO", "SES_RECIPIENTS", "SES_REGION",
        "SES_CROSS_ACCOUNT_ROLE_ARN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
        "X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET", "X_BEARER_TOKEN"
    )
    $Merged = @{}
    $CurrentCfg = aws lambda get-function-configuration --function-name $LambdaName --region $Region --output json | ConvertFrom-Json
    if ($CurrentCfg.Environment.Variables) {
        $CurrentCfg.Environment.Variables.PSObject.Properties | ForEach-Object { $Merged[$_.Name] = $_.Value }
    }
    $EnvVars -split "," | ForEach-Object {
        $pair = $_ -split "=", 2
        if ($pair.Count -eq 2) {
            $key = $pair[0]
            if ($PreserveKeys -notcontains $key -or -not $Merged.ContainsKey($key)) {
                $Merged[$key] = $pair[1]
            }
        }
    }
    $MergedEnv = ($Merged.GetEnumerator() | Sort-Object Name | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ","
    aws lambda update-function-configuration --function-name $LambdaName --environment "Variables={$MergedEnv}" --region $Region | Out-Null
    if ($Merged["PLACEMENT_MODE"]) {
        Write-Host "Lambda placement mode preserved: $($Merged['PLACEMENT_MODE'])"
    }
}
$LambdaArn = (aws lambda get-function --function-name $LambdaName --region $Region --query Configuration.FunctionArn --output text).Trim()

# --- Fan mezzanine extract Lambda (PR-10d FFmpeg) ---
Write-Host "Packaging fan extract Lambda..."
$FanExtractBuild = Join-Path $PSScriptRoot ".." "deploy" "fan-extract-lambda"
if (Test-Path $FanExtractBuild) { Remove-Item $FanExtractBuild -Recurse -Force }
New-Item -ItemType Directory -Path (Join-Path $FanExtractBuild "bin") -Force | Out-Null
pip install -r (Join-Path $PSScriptRoot ".." "services" "api" "requirements-lambda.txt") `
    -t $FanExtractBuild `
    --platform manylinux2014_x86_64 `
    --implementation cp `
    --python-version 3.12 `
    --only-binary=:all: `
    --upgrade `
    --quiet
Copy-Item -Recurse (Join-Path $PSScriptRoot ".." "services" "api" "app") $FanExtractBuild
Copy-Item (Join-Path $PSScriptRoot ".." "services" "lambda" "fan_mezzanine_extract" "handler.py") $FanExtractBuild

$FfmpegLinuxDir = Join-Path $PSScriptRoot ".." "deploy" "ffmpeg-linux"
$FfmpegLinuxBin = Join-Path $FfmpegLinuxDir "ffmpeg"
if (-not (Test-Path $FfmpegLinuxBin)) {
    Write-Host "Downloading static FFmpeg for fan extract Lambda..."
    New-Item -ItemType Directory -Force -Path $FfmpegLinuxDir | Out-Null
    $FfmpegTar = Join-Path $env:TEMP "ffmpeg-linux-static.tar.xz"
    Invoke-WebRequest -Uri "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz" -OutFile $FfmpegTar
    tar -xf $FfmpegTar -C $FfmpegLinuxDir --strip-components=1
}
Copy-Item $FfmpegLinuxBin (Join-Path $FanExtractBuild "bin" "ffmpeg")

$FanExtractZip = Join-Path $PSScriptRoot ".." "deploy" "maliburoad-fan-extract.zip"
if (Test-Path $FanExtractZip) { Remove-Item $FanExtractZip -Force }
Compress-Archive -Path (Join-Path $FanExtractBuild "*") -DestinationPath $FanExtractZip -Force

$FanExtractS3Key = "_deploy/maliburoad-fan-extract.zip"
Write-Host "Uploading fan extract bundle to s3://$SourceBucket/$FanExtractS3Key..."
aws s3 cp $FanExtractZip "s3://$SourceBucket/$FanExtractS3Key" --region $Region | Out-Null

$FanExtractEnv = "FAN_EXTRACT_MODE=ffmpeg,CREATIVE_SOURCE_BUCKET=$SourceBucket,FAN_DERIVED_BUCKET=$FanDerivedBucket,MEZZANINE_SOURCE_KEY=fan/film/source/MalibuRoad_MotionPicture.mp4,FFMPEG_PATH=/var/task/bin/ffmpeg"
$FanExtractExists = aws lambda get-function --function-name $FanExtractLambdaName --region $Region 2>$null
if (-not $FanExtractExists) {
    Write-Host "Creating Lambda $FanExtractLambdaName..."
    aws lambda create-function `
        --function-name $FanExtractLambdaName `
        --runtime python3.12 `
        --role $RoleArn `
        --handler handler.handler `
        --code "S3Bucket=$SourceBucket,S3Key=$FanExtractS3Key" `
        --timeout 300 `
        --memory-size 2048 `
        --environment "Variables={$FanExtractEnv}" `
        --tags Project=maliburoad `
        --region $Region | Out-Null
} else {
    Write-Host "Updating Lambda $FanExtractLambdaName..."
    aws lambda update-function-code --function-name $FanExtractLambdaName --s3-bucket $SourceBucket --s3-key $FanExtractS3Key --region $Region | Out-Null
    Start-Sleep -Seconds 5
    aws lambda update-function-configuration `
        --function-name $FanExtractLambdaName `
        --timeout 300 `
        --memory-size 2048 `
        --environment "Variables={$FanExtractEnv}" `
        --region $Region | Out-Null
}
$FanExtractArn = (aws lambda get-function --function-name $FanExtractLambdaName --region $Region --query Configuration.FunctionArn --output text).Trim()
aws lambda add-permission `
    --function-name $FanExtractLambdaName `
    --statement-id "api-invoke-fan-extract" `
    --action lambda:InvokeFunction `
    --principal lambda.amazonaws.com `
    --source-arn $LambdaArn `
    --region $Region 2>$null | Out-Null

# --- API Gateway HTTP API ---
$ApiId = aws apigatewayv2 get-apis --region $Region --query "Items[?Name=='$ApiName'].ApiId" --output text
if (-not $ApiId) {
    Write-Host "Creating HTTP API $ApiName..."
    $ApiId = (aws apigatewayv2 create-api --name $ApiName --protocol-type HTTP --tags Project=maliburoad --region $Region --query ApiId --output text).Trim()
    $IntegrationId = (aws apigatewayv2 create-integration --api-id $ApiId --integration-type AWS_PROXY --integration-uri $LambdaArn --payload-format-version "2.0" --region $Region --query IntegrationId --output text).Trim()
    aws apigatewayv2 create-route --api-id $ApiId --route-key "ANY /{proxy+}" --target "integrations/$IntegrationId" --region $Region | Out-Null
    aws apigatewayv2 create-route --api-id $ApiId --route-key "ANY /" --target "integrations/$IntegrationId" --region $Region | Out-Null
    aws apigatewayv2 create-stage --api-id $ApiId --stage-name prod --auto-deploy --region $Region | Out-Null
    aws lambda add-permission --function-name $LambdaName --statement-id "apigateway-$ApiId" --action lambda:InvokeFunction --principal apigateway.amazonaws.com --source-arn "arn:aws:execute-api:${Region}:${Account}:${ApiId}/*" --region $Region 2>$null | Out-Null
}
$ApiUrl = (aws apigatewayv2 get-apis --region $Region --query "Items[?ApiId=='$ApiId'].ApiEndpoint" --output text).Trim() + "/prod"
$CustomApiDomain = "api.montgomerymarkland.com"
$CustomApiCheck = aws apigatewayv2 get-domain-name --domain-name $CustomApiDomain --region $Region 2>$null
if ($CustomApiCheck) {
    $ApiUrl = "https://$CustomApiDomain"
    Write-Host "API URL (custom domain): $ApiUrl"
} else {
    Write-Host "API URL: $ApiUrl"
}

function Resolve-AcmCertArn {
    param([string]$DomainName)
    $raw = aws acm list-certificates --region $Region --certificate-statuses ISSUED --output json 2>$null
    if (-not $raw) { return $null }
    $parsed = $raw | ConvertFrom-Json
    foreach ($cert in $parsed.CertificateSummaryList) {
        if ($cert.DomainName -eq $DomainName) {
            return $cert.CertificateArn
        }
        $sans = $cert.SubjectAlternativeNameSummary
        if ($sans -is [string] -and $sans -like "*$DomainName*") {
            return $cert.CertificateArn
        }
        if ($sans -is [System.Array]) {
            foreach ($san in $sans) {
                if ($san -eq $DomainName) { return $cert.CertificateArn }
            }
        }
    }
    return $null
}

function Ensure-PrivateBucket {
    param([string]$BucketName)
    $Exists = aws s3api head-bucket --bucket $BucketName 2>$null
    if (-not $Exists) {
        Write-Host "Creating private S3 bucket $BucketName..."
        if ($Region -eq "us-east-1") {
            aws s3api create-bucket --bucket $BucketName --region $Region | Out-Null
        } else {
            aws s3api create-bucket --bucket $BucketName --region $Region --create-bucket-configuration LocationConstraint=$Region | Out-Null
        }
        aws s3api put-bucket-tagging --bucket $BucketName --tagging "TagSet=[{Key=Project,Value=maliburoad}]"
    }
    aws s3api put-public-access-block --bucket $BucketName --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
}

Ensure-PrivateBucket -BucketName $SourceBucket
Ensure-PrivateBucket -BucketName $DerivedBucket
Ensure-PrivateBucket -BucketName $FanDerivedBucket
$FanLifecyclePath = Join-Path $PSScriptRoot ".." "deploy" "fan-derived-lifecycle.json"
@'
{
  "Rules": [{
    "ID": "fan-derived-7d-ttl",
    "Status": "Enabled",
    "Filter": { "Prefix": "fan/" },
    "Expiration": { "Days": 7 }
  }]
}
'@ | Set-Content $FanLifecyclePath -Encoding utf8
aws s3api put-bucket-lifecycle-configuration --bucket $FanDerivedBucket --lifecycle-configuration file://$FanLifecyclePath --region $Region 2>$null
$FanCorsPath = Join-Path $PSScriptRoot ".." "deploy" "fan-derived-cors.json"
@'
{
  "CORSRules": [{
    "AllowedOrigins": [
      "https://www.montgomerymarkland.com",
      "https://montgomerymarkland.com",
      "http://localhost:3000",
      "http://localhost:3456",
      "http://localhost:3457"
    ],
    "AllowedMethods": ["GET", "HEAD"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["Content-Length", "Content-Type", "ETag"],
    "MaxAgeSeconds": 3600
  }]
}
'@ | Set-Content $FanCorsPath -Encoding utf8
aws s3api put-bucket-cors --bucket $FanDerivedBucket --cors-configuration file://$FanCorsPath --region $Region 2>$null

if ($GreenStack) {
    $StatusPath = Join-Path $RepoRoot "infra" "green" "LATEST-PHASE2.json"
} else {
    $StatusPath = Join-Path $RepoRoot "infra" "LATEST-STATUS.json"
}
$ExistingStatus = @{}
if (Test-Path $StatusPath) {
    $ExistingStatus = Get-Content $StatusPath -Raw | ConvertFrom-Json
}

# --- Build & deploy hub to S3 ---
$env:MALIBUROAD_API_URL = $ApiUrl
$env:MALIBUROAD_CANONICAL_URL = "https://www.montgomerymarkland.com"
node scripts/enrich-fan-catalog-browse.mjs
npm run build:hub
npm run verify:seo

$BucketExists = aws s3api head-bucket --bucket $HubBucket 2>$null
if (-not $BucketExists) {
    Write-Host "Creating S3 bucket $HubBucket..."
    if ($Region -eq "us-east-1") {
        aws s3api create-bucket --bucket $HubBucket --region $Region | Out-Null
    } else {
        aws s3api create-bucket --bucket $HubBucket --region $Region --create-bucket-configuration LocationConstraint=$Region | Out-Null
    }
    aws s3api put-bucket-tagging --bucket $HubBucket --tagging "TagSet=[{Key=Project,Value=maliburoad}]"
    $WebsiteConfig = '{"IndexDocument":{"Suffix":"index.html"},"ErrorDocument":{"Key":"index.html"}}'
    aws s3api put-bucket-website --bucket $HubBucket --website-configuration $WebsiteConfig
    $PublicPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "PublicReadGetObject",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::${HubBucket}/*"
  }]
}
"@
    aws s3api put-public-access-block --bucket $HubBucket --public-access-block-configuration BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false
    aws s3api put-bucket-policy --bucket $HubBucket --policy $PublicPolicy
}

$HubDist = Join-Path $PSScriptRoot ".." "hub" "dist"
Write-Host "Syncing hub to s3://$HubBucket..."
aws s3 sync $HubDist "s3://$HubBucket" --delete --region $Region --cache-control "public,max-age=300"

$HubCfId = $ExistingStatus.hubCloudFrontDistributionId
if (-not $HubCfId) { $HubCfId = $ExistingStatus.cloudFrontDistributionId }
$HubCfDomain = $ExistingStatus.hubCloudFrontDomain
if ($GreenStack) {
    if (-not $HubCfId -or $HubCfId -eq "E2NCP6GFMOAJZT") {
        Write-Host "Creating green hub CloudFront (no aliases)..."
        $HubOrigin = "${HubBucket}.s3-website-${Region}.amazonaws.com"
        $CallerRef = "$Prefix-hub-green-$(Get-Date -Format 'yyyyMMddHHmmss')"
        $HubCfConfig = @"
{
  "CallerReference": "$CallerRef",
  "Aliases": { "Quantity": 0 },
  "DefaultRootObject": "index.html",
  "Origins": {
    "Quantity": 1,
    "Items": [{
      "Id": "S3-$HubBucket",
      "DomainName": "$HubOrigin",
      "CustomOriginConfig": {
        "HTTPPort": 80,
        "HTTPSPort": 443,
        "OriginProtocolPolicy": "http-only",
        "OriginSslProtocols": { "Quantity": 1, "Items": ["TLSv1.2"] },
        "OriginReadTimeout": 30,
        "OriginKeepaliveTimeout": 5
      },
      "ConnectionAttempts": 3,
      "ConnectionTimeout": 10
    }]
  },
  "DefaultCacheBehavior": {
    "TargetOriginId": "S3-$HubBucket",
    "ViewerProtocolPolicy": "redirect-to-https",
    "AllowedMethods": { "Quantity": 2, "Items": ["GET", "HEAD"], "CachedMethods": { "Quantity": 2, "Items": ["GET", "HEAD"] } },
    "Compress": true,
    "ForwardedValues": { "QueryString": false, "Cookies": { "Forward": "none" } },
    "MinTTL": 0,
    "DefaultTTL": 300,
    "MaxTTL": 86400
  },
  "Comment": "maliburoad hub green stack",
  "Enabled": true,
  "ViewerCertificate": { "CloudFrontDefaultCertificate": true, "MinimumProtocolVersion": "TLSv1"
  }
}
"@
        $HubCfConfigPath = Join-Path $RepoRoot "deploy" "hub-green-cf-config.json"
        New-Item -ItemType Directory -Path (Split-Path $HubCfConfigPath) -Force | Out-Null
        $HubCfConfig | Set-Content $HubCfConfigPath -Encoding utf8
        $CreateHubCf = aws cloudfront create-distribution --distribution-config file://$HubCfConfigPath --region $Region | ConvertFrom-Json
        $HubCfId = $CreateHubCf.Distribution.Id
        $HubCfDomain = $CreateHubCf.Distribution.DomainName
        Write-Host "Green hub CloudFront: $HubCfId -> $HubCfDomain"
    } else {
        Write-Host "Green hub CloudFront exists: $HubCfId ($HubCfDomain)"
    }
    $HubUrl = "https://$HubCfDomain"
} else {
    if (-not $HubCfId) { $HubCfId = "E2NCP6GFMOAJZT" }
    if ($HubCfId) {
        & (Join-Path $PSScriptRoot "patch-hub-cloudfront-share.ps1") -DistributionId $HubCfId
        Write-Host "Invalidating CloudFront $HubCfId (SEO + hub pages)..."
        aws cloudfront create-invalidation --distribution-id $HubCfId --paths "/robots.txt" "/sitemap.xml" "/llms.txt" "/index.html" "/watch.html" "/decode.html" "/about.html" "/review.html" "/studio.html" "/css/studio.css" "/js/config.js" "/js/studio.js" "/js/studio-browse.js" "/js/share-sheet.js" "/data/fan-*.json" "/like/*" "/s/*" "/fan/share/*" | Out-Null
    }
    $HubUrl = "https://www.montgomerymarkland.com"
}

# --- Build & deploy ops command center ---
$env:MALIBUROAD_OPS_URL = "https://$OpsDomain"
npm run build:ops

$OpsBucketExists = aws s3api head-bucket --bucket $OpsBucket 2>$null
if (-not $OpsBucketExists) {
    Write-Host "Creating S3 bucket $OpsBucket..."
    if ($Region -eq "us-east-1") {
        aws s3api create-bucket --bucket $OpsBucket --region $Region | Out-Null
    } else {
        aws s3api create-bucket --bucket $OpsBucket --region $Region --create-bucket-configuration LocationConstraint=$Region | Out-Null
    }
    aws s3api put-bucket-tagging --bucket $OpsBucket --tagging "TagSet=[{Key=Project,Value=maliburoad}]"
    $OpsWebsiteConfig = '{"IndexDocument":{"Suffix":"index.html"},"ErrorDocument":{"Key":"index.html"}}'
    aws s3api put-bucket-website --bucket $OpsBucket --website-configuration $OpsWebsiteConfig
    $OpsPublicPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "PublicReadGetObject",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::${OpsBucket}/*"
  }]
}
"@
    aws s3api put-public-access-block --bucket $OpsBucket --public-access-block-configuration BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false
    aws s3api put-bucket-policy --bucket $OpsBucket --policy $OpsPublicPolicy
}

$OpsDist = Join-Path $PSScriptRoot ".." "ops" "dist"
Write-Host "Syncing ops to s3://$OpsBucket..."
aws s3 sync $OpsDist "s3://$OpsBucket" --delete --region $Region

$OpsOrigin = "${OpsBucket}.s3-website-${Region}.amazonaws.com"
$CertArn = $ExistingStatus.acmCertificateArnOps
if (-not $CertArn -or $CertArn -eq "None") {
    $CertArn = Resolve-AcmCertArn -DomainName $OpsDomain
}
if (-not $CertArn -or $CertArn -eq "None") {
    $CertArn = $ExistingStatus.acmCertificateArn
}
if (-not $CertArn -or $CertArn -eq "None") {
    $CertArn = Resolve-AcmCertArn -DomainName "montgomerymarkland.com"
}

$OpsCfId = $ExistingStatus.opsCloudFrontDistributionId
if ($GreenStack -and $OpsCfId -eq "EFX2BJDHBD15I") { $OpsCfId = $null }
$OpsCfDomain = $ExistingStatus.opsCloudFrontDomain
if (-not $OpsCfId -or $OpsCfId -eq "None") {
    $aliasBlock = if ($GreenStack) {
        '"Aliases": { "Quantity": 0 },'
    } else {
        "`"Aliases`": { `"Quantity`": 1, `"Items`": [`"$OpsDomain`"] },"
    }
    $viewerCert = if ($GreenStack) {
        '"ViewerCertificate": { "CloudFrontDefaultCertificate": true, "MinimumProtocolVersion": "TLSv1" }'
    } else {
        "`"ViewerCertificate`": { `"ACMCertificateArn`": `"$CertArn`", `"SSLSupportMethod`": `"sni-only`", `"MinimumProtocolVersion`": `"TLSv1.2_2021`" }"
    }
    Write-Host "Creating CloudFront distribution$(if ($GreenStack) { ' (green, no aliases)' } else { " for $OpsDomain" })..."
    $CallerRef = "$Prefix-ops-$(Get-Date -Format 'yyyyMMddHHmmss')"
    $CfConfig = @"
{
  "CallerReference": "$CallerRef",
  $aliasBlock
  "DefaultRootObject": "index.html",
  "Origins": {
    "Quantity": 1,
    "Items": [{
      "Id": "S3-$OpsBucket",
      "DomainName": "$OpsOrigin",
      "OriginPath": "",
      "CustomHeaders": { "Quantity": 0 },
      "CustomOriginConfig": {
        "HTTPPort": 80,
        "HTTPSPort": 443,
        "OriginProtocolPolicy": "http-only",
        "OriginSslProtocols": { "Quantity": 1, "Items": ["TLSv1.2"] },
        "OriginReadTimeout": 30,
        "OriginKeepaliveTimeout": 5
      },
      "ConnectionAttempts": 3,
      "ConnectionTimeout": 10
    }]
  },
  "DefaultCacheBehavior": {
    "TargetOriginId": "S3-$OpsBucket",
    "ViewerProtocolPolicy": "redirect-to-https",
    "AllowedMethods": { "Quantity": 2, "Items": ["GET", "HEAD"], "CachedMethods": { "Quantity": 2, "Items": ["GET", "HEAD"] } },
    "Compress": true,
    "ForwardedValues": { "QueryString": false, "Cookies": { "Forward": "none" } },
    "MinTTL": 0,
    "DefaultTTL": 300,
    "MaxTTL": 86400
  },
  "Comment": "maliburoad ops command center",
  "Enabled": true,
  $viewerCert
}
"@
    $CfConfigPath = Join-Path $PSScriptRoot ".." "deploy" "ops-cf-config.json"
    New-Item -ItemType Directory -Path (Split-Path $CfConfigPath) -Force | Out-Null
    $CfConfig | Set-Content $CfConfigPath -Encoding utf8
    $CreateCf = aws cloudfront create-distribution --distribution-config file://$CfConfigPath --region $Region | ConvertFrom-Json
    $OpsCfId = $CreateCf.Distribution.Id
    $OpsCfDomain = $CreateCf.Distribution.DomainName
    Write-Host "Ops CloudFront: $OpsCfId -> $OpsCfDomain"
} else {
    Write-Host "Ops CloudFront exists: $OpsCfId ($OpsCfDomain)"
}

$OpsUrl = if ($GreenStack -and $OpsCfDomain) { "https://$OpsCfDomain" } else { "https://$OpsDomain" }

# --- Write deploy status ---
$Status = @{
    project = "maliburoad"
    version = "1.0.0-pr10-fan-studio"
    updatedAt = (Get-Date -Format "yyyy-MM-dd")
    phase = "phase1"
    canonicalDomain = "montgomerymarkland.com"
    canonicalUrl = "https://www.montgomerymarkland.com"
    domainRegistered = $true
    hubUrl = $HubUrl
    apiUrl = $ApiUrl
    hubBucket = $HubBucket
    opsBucket = $OpsBucket
    opsUrl = $OpsUrl
    opsCloudFrontDistributionId = $OpsCfId
    opsCloudFrontDomain = $OpsCfDomain
    hubCloudFrontDistributionId = $HubCfId
    hubCloudFrontDomain = $HubCfDomain
    eventsTable = $EventsTable
    creativeJobsTable = $CreativeJobsTable
    placementBundlesTable = $PlacementBundlesTable
    fanJobsTable = $FanJobsTable
    creativesSourceBucket = $SourceBucket
    creativesDerivedBucket = $DerivedBucket
    fanDerivedBucket = $FanDerivedBucket
    awsAccount = $Account
    awsRegion = $Region
    roadmap = @{
        completed = @("pr1-creative-plane", "pr2-ops-command-center", "pr3-hitl-persistence", "pr4-live-adapters", "pr9-seo-optimization", "pr10-fan-studio")
        next = "pr10d-scene-clip-ffmpeg-or-gsc-sitemap"
        deferredEnd = @("pr5-ai-caption-translation-lane")
    }
    fanStudio = @{
        hubPage = "/studio.html"
        templates = @("poster_style", "meme_card", "quote_card", "scene_clip", "trailer_recut")
        rateLimitPerHour = 5
    }
    nextStep = "pr10d-scene-clip-ffmpeg-or-gsc-sitemap"
} | ConvertTo-Json -Depth 4

if ($GreenStack) {
    $GreenDir = Join-Path $RepoRoot "infra" "green"
    New-Item -ItemType Directory -Path $GreenDir -Force | Out-Null
    $Phase2Path = Join-Path $GreenDir "LATEST-PHASE2.json"
    $ExistingPhase2 = @{}
    if (Test-Path $Phase2Path) {
        $ExistingPhase2 = Get-Content $Phase2Path -Raw | ConvertFrom-Json
    }
    $CutoverComplete = $ExistingPhase2.status -in @("2e_complete", "2f_complete", "2e_cutover_complete", "2f_cutover_complete")
    $DeployStamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    $Phase2Obj = [ordered]@{
        updated_at = $DeployStamp
        last_green_deploy = $DeployStamp
        phase = "corporate_aws_phase2_parallel_stack"
        blue_account = "100002491542"
        green_account = $Account
        status = if ($CutoverComplete) { $ExistingPhase2.status } else { "2b_2c_deployed" }
        green_hub_url = if ($CutoverComplete -and $ExistingPhase2.production_urls.hub) { $ExistingPhase2.production_urls.hub } else { $HubUrl }
        green_ops_url = if ($CutoverComplete -and $ExistingPhase2.production_urls.ops) { $ExistingPhase2.production_urls.ops } else { $OpsUrl }
        green_api_url = if ($CutoverComplete -and $ExistingPhase2.green_api_url) { $ExistingPhase2.green_api_url } else { $ApiUrl }
        blue_cloudfront = @{ hub = "E2NCP6GFMOAJZT"; ops = "EFX2BJDHBD15I" }
        green_cloudfront_deploy = @{ hub = $HubCfId; ops = $OpsCfId; hub_domain = $HubCfDomain; ops_domain = $OpsCfDomain; note = "Non-aliased smoke CF from green deploy" }
        next_steps = if ($CutoverComplete) { $ExistingPhase2.next_steps } else { @("2d smoke green cloudfront.net URLs", "2a complete S3 content sync from blue", "2e alias cutover — Principal HITL") }
        hitl_gates = if ($CutoverComplete) { $ExistingPhase2.hitl_gates } else { @("2e_alias_cutover", "2f_api_dns_cutover") }
    }
    if ($CutoverComplete) {
        $Phase2Obj.green_cloudfront = $ExistingPhase2.green_cloudfront
        $Phase2Obj.production_urls = $ExistingPhase2.production_urls
        foreach ($key in @("green_cert_arn", "green_api_domain", "green_api_regional", "green_api_cert_arn", "cutover_2e", "cutover_2f", "smoke_2d")) {
            if ($ExistingPhase2.PSObject.Properties.Name -contains $key) { $Phase2Obj[$key] = $ExistingPhase2.$key }
        }
    } else {
        $Phase2Obj.green_cloudfront = @{ hub = $HubCfId; ops = $OpsCfId; hub_domain = $HubCfDomain; ops_domain = $OpsCfDomain }
    }
    ($Phase2Obj | ConvertTo-Json -Depth 6) | Set-Content $Phase2Path -Encoding utf8

    $GreenStatus = $Status | ConvertFrom-Json
    if ($CutoverComplete) {
        $GreenStatus.phase = "green_stack_live"
        $GreenStatus.hubUrl = $ExistingPhase2.production_urls.hub
        $GreenStatus.opsUrl = $ExistingPhase2.production_urls.ops
        $GreenStatus.hubCloudFrontDistributionId = $ExistingPhase2.green_cloudfront.hub
        $GreenStatus.hubCloudFrontDomain = $ExistingPhase2.green_cloudfront.hub_domain
        $GreenStatus.opsCloudFrontDistributionId = $ExistingPhase2.green_cloudfront.ops
        $GreenStatus.opsCloudFrontDomain = $ExistingPhase2.green_cloudfront.ops_domain
        $GreenStatus | Add-Member -NotePropertyName deployCloudFront -NotePropertyValue ([pscustomobject]@{
            hub = $HubCfId; hubDomain = $HubCfDomain; ops = $OpsCfId; opsDomain = $OpsCfDomain
        }) -Force
    }
    ($GreenStatus | ConvertTo-Json -Depth 5) | Set-Content (Join-Path $GreenDir "LATEST-STATUS.json") -Encoding utf8
    Write-Host "Green status: infra/green/LATEST-PHASE2.json$(if ($CutoverComplete) { ' (cutover state preserved)' } else { '' })"
} else {
    $Status | Set-Content (Join-Path $RepoRoot "infra" "LATEST-STATUS.json") -Encoding utf8
}

Write-Host ""
Write-Host "=== Deploy complete ==="
Write-Host "Hub:  $HubUrl"
Write-Host "Ops:  $OpsUrl ($OpsCfDomain)"
Write-Host "API:  $ApiUrl"
if ($GreenStack) {
    Write-Host "GREEN: smoke via *.cloudfront.net URLs above — no DNS cutover yet"
} else {
    Write-Host "DNS:  Point montgomerymarkland.com to CloudFront (see README)"
}
Write-Host "Status written to infra/$(if ($GreenStack) { 'green/' })LATEST-STATUS.json"