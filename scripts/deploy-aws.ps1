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
$LambdaName = "$Prefix-api"
$ApiName = "$Prefix-http-api"
$RoleName = "$Prefix-lambda-role"

Write-Host "Deploying Malibu Road to AWS account $Account ($Region)"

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
        "arn:aws:dynamodb:${Region}:${Account}:table/${PlacementBundlesTable}"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:HeadObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::${SourceBucket}",
        "arn:aws:s3:::${SourceBucket}/*",
        "arn:aws:s3:::${DerivedBucket}",
        "arn:aws:s3:::${DerivedBucket}/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["ses:SendEmail", "ses:SendRawEmail"],
      "Resource": "*"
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
Copy-Item (Join-Path $PSScriptRoot ".." "hub" "platforms.json") $BuildDir

$ZipPath = Join-Path $PSScriptRoot ".." "deploy" "maliburoad-api.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $BuildDir "*") -DestinationPath $ZipPath -Force

# --- Lambda function ---
$LambdaExists = aws lambda get-function --function-name $LambdaName --region $Region 2>$null
$EnvVars = "USE_DYNAMODB=true,EVENTS_TABLE=$EventsTable,CREATIVE_JOBS_TABLE=$CreativeJobsTable,PLACEMENT_BUNDLES_TABLE=$PlacementBundlesTable,CREATIVE_SOURCE_BUCKET=$SourceBucket,CREATIVE_DERIVED_BUCKET=$DerivedBucket,VALIDATE_SOURCE_ASSETS=true,PLACEMENT_MODE=stub,CANONICAL_URL=https://montgomerymarkland.com,PLATFORMS_PATH=platforms.json,API_GATEWAY_STAGE=prod"
if (-not $LambdaExists) {
    Write-Host "Creating Lambda $LambdaName..."
    aws lambda create-function `
        --function-name $LambdaName `
        --runtime python3.12 `
        --role $RoleArn `
        --handler app.main.handler `
        --zip-file "fileb://$ZipPath" `
        --timeout 30 `
        --memory-size 256 `
        --environment "Variables={$EnvVars}" `
        --tags Project=maliburoad `
        --region $Region | Out-Null
} else {
    Write-Host "Updating Lambda $LambdaName..."
    aws lambda update-function-code --function-name $LambdaName --zip-file "fileb://$ZipPath" --region $Region | Out-Null
    Start-Sleep -Seconds 3
    aws lambda update-function-configuration --function-name $LambdaName --environment "Variables={$EnvVars}" --region $Region | Out-Null
}
$LambdaArn = (aws lambda get-function --function-name $LambdaName --region $Region --query Configuration.FunctionArn --output text).Trim()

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

$StatusPath = Join-Path $PSScriptRoot ".." "infra" "LATEST-STATUS.json"
$ExistingStatus = @{}
if (Test-Path $StatusPath) {
    $ExistingStatus = Get-Content $StatusPath -Raw | ConvertFrom-Json
}

# --- Build & deploy hub to S3 ---
$env:MALIBUROAD_API_URL = $ApiUrl
$env:MALIBUROAD_CANONICAL_URL = "https://www.montgomerymarkland.com"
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

$HubCfId = $ExistingStatus.cloudFrontDistributionId
if (-not $HubCfId) { $HubCfId = "E2NCP6GFMOAJZT" }
if ($HubCfId) {
    Write-Host "Invalidating CloudFront $HubCfId (SEO + hub pages)..."
    aws cloudfront create-invalidation --distribution-id $HubCfId --paths "/robots.txt" "/sitemap.xml" "/llms.txt" "/index.html" "/watch.html" "/decode.html" "/about.html" "/review.html" "/like/*" | Out-Null
}

$HubUrl = "https://www.montgomerymarkland.com"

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
    $CertArn = (aws acm list-certificates --region $Region --certificate-statuses ISSUED --query "CertificateSummaryList[?contains(SubjectAlternativeNameSummary, 'ops.montgomerymarkland.com')].CertificateArn | [0]" --output text).Trim()
}
if (-not $CertArn -or $CertArn -eq "None") {
    $CertArn = $ExistingStatus.acmCertificateArn
}
if (-not $CertArn -or $CertArn -eq "None") {
    $CertArn = (aws acm list-certificates --region $Region --query "CertificateSummaryList[?DomainName=='montgomerymarkland.com'].CertificateArn | [0]" --output text).Trim()
}

$OpsCfId = $ExistingStatus.opsCloudFrontDistributionId
$OpsCfDomain = $ExistingStatus.opsCloudFrontDomain
if (-not $OpsCfId -or $OpsCfId -eq "None") {
    Write-Host "Creating CloudFront distribution for $OpsDomain..."
    $CallerRef = "$Prefix-ops-$(Get-Date -Format 'yyyyMMddHHmmss')"
    $CfConfig = @"
{
  "CallerReference": "$CallerRef",
  "Aliases": { "Quantity": 1, "Items": ["$OpsDomain"] },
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
  "ViewerCertificate": {
    "ACMCertificateArn": "$CertArn",
    "SSLSupportMethod": "sni-only",
    "MinimumProtocolVersion": "TLSv1.2_2021"
  }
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

$OpsUrl = "https://$OpsDomain"

# --- Write deploy status ---
$Status = @{
    project = "maliburoad"
    version = "0.9.0-pr9-seo-optimization"
    updatedAt = (Get-Date -Format "yyyy-MM-dd")
    phase = "phase0"
    canonicalDomain = "montgomerymarkland.com"
    domainRegistered = $false
    hubUrl = $HubUrl
    apiUrl = $ApiUrl
    hubBucket = $HubBucket
    opsBucket = $OpsBucket
    opsUrl = $OpsUrl
    opsCloudFrontDistributionId = $OpsCfId
    opsCloudFrontDomain = $OpsCfDomain
    eventsTable = $EventsTable
    creativeJobsTable = $CreativeJobsTable
    placementBundlesTable = $PlacementBundlesTable
    creativesSourceBucket = $SourceBucket
    creativesDerivedBucket = $DerivedBucket
    awsAccount = $Account
    awsRegion = $Region
    nextStep = "pr10-fan-studio-or-gsc-sitemap-submit"
} | ConvertTo-Json -Depth 3

$Status | Set-Content (Join-Path $PSScriptRoot ".." "infra" "LATEST-STATUS.json") -Encoding utf8

Write-Host ""
Write-Host "=== Deploy complete ==="
Write-Host "Hub:  $HubUrl"
Write-Host "Ops:  $OpsUrl ($OpsCfDomain)"
Write-Host "API:  $ApiUrl"
Write-Host "DNS:  Point montgomerymarkland.com to CloudFront (see README)"
Write-Host "Status written to infra/LATEST-STATUS.json"