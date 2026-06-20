# Ensure canonical master MP4 exists in green creatives bucket.
param(
    [string]$GreenAccount = "371397508650",
    [string]$BlueAccount = "100002491542",
    [string]$Key = "fan/film/source/MalibuRoad_MotionPicture.mp4",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
$Region = "us-east-1"
$GreenBucket = "maliburoad-creatives-source-$GreenAccount"
$BlueBucket = "maliburoad-creatives-source-$BlueAccount"

if ($Profile) { $env:AWS_PROFILE = $Profile }
$roleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$creds = aws sts assume-role --role-arn $roleArn --role-session-name "ensure-green-master" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
$env:AWS_DEFAULT_REGION = $Region
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$head = aws s3api head-object --bucket $GreenBucket --key $Key --region $Region 2>$null
if ($head) {
    $size = (aws s3api head-object --bucket $GreenBucket --key $Key --region $Region --query ContentLength --output text).Trim()
    Write-Host "Green master exists: s3://$GreenBucket/$Key ($size bytes)"
    exit 0
}

Write-Host "Copying master from s3://$BlueBucket/$Key to green..."
Remove-Item Env:AWS_ACCESS_KEY_ID, Env:AWS_SECRET_ACCESS_KEY, Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue
if ($Profile) { $env:AWS_PROFILE = $Profile }
aws s3 cp "s3://$BlueBucket/$Key" "s3://$GreenBucket/$Key" --region $Region
Write-Host "Copied to s3://$GreenBucket/$Key"