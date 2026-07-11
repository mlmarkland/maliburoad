# IAM for agent curation: Rekognition DetectFaces + Collection + agent_curation SM secret
param(
    [string]$GreenAccount = "371397508650",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" }),
    [string]$RoleName = "maliburoad-lambda-role",
    [string]$PolicyName = "maliburoad-agent-curation"
)

$ErrorActionPreference = "Stop"
$Region = "us-east-1"
if ($Profile) { $env:AWS_PROFILE = $Profile }
$creds = aws sts assume-role --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" --role-session-name "patch-curation-iam" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$doc = @{
  Version = "2012-10-17"
  Statement = @(
    @{
      Sid = "RekognitionFacesAndCollection"
      Effect = "Allow"
      Action = @(
        "rekognition:DetectFaces"
        "rekognition:IndexFaces"
        "rekognition:SearchFaces"
        "rekognition:SearchFacesByImage"
        "rekognition:CreateCollection"
        "rekognition:DescribeCollection"
        "rekognition:ListCollections"
        "rekognition:ListFaces"
        "rekognition:DeleteFaces"
      )
      Resource = "*"
    }
    @{
      Sid = "AgentCurationSecrets"
      Effect = "Allow"
      Action = @("secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret")
      Resource = @(
        "arn:aws:secretsmanager:${Region}:${GreenAccount}:secret:maliburoad-imagine*"
        "arn:aws:secretsmanager:${Region}:${GreenAccount}:secret:maliburoad/gen/agent_curation*"
        "arn:aws:secretsmanager:${Region}:${GreenAccount}:secret:maliburoad/gen/grok_imagine*"
      )
    }
    @{
      Sid = "CurationThumbsRead"
      Effect = "Allow"
      Action = @("s3:GetObject", "s3:PutObject", "s3:HeadObject", "s3:ListBucket")
      Resource = @(
        "arn:aws:s3:::maliburoad-creatives-source-${GreenAccount}"
        "arn:aws:s3:::maliburoad-creatives-source-${GreenAccount}/fan/*"
        "arn:aws:s3:::maliburoad-creatives-source-${GreenAccount}/thumbs/*"
      )
    }
  )
}

$tmp = Join-Path $env:TEMP "maliburoad-agent-curation-iam.json"
# AWS CLI needs raw JSON without PS type metadata
($doc | ConvertTo-Json -Depth 8) | Set-Content $tmp -Encoding ascii
aws iam put-role-policy --role-name $RoleName --policy-name $PolicyName --policy-document "file://$tmp"
Write-Host "Put inline policy $PolicyName on $RoleName (Rekognition Collection + SM + thumbs)"
Write-Host "Collection name used by code: maliburoad-hero-faces (created on first IndexFaces)"
