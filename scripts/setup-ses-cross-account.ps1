# Cross-account SES: god account role trusted by Malibu green Lambda.
param(
    [string]$GodAccount = "100002491542",
    [string]$GreenAccount = "371397508650",
    [string]$RoleName = "maliburoad-ses-sender",
    [string]$GreenLambdaRole = "maliburoad-lambda-role",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
if ($Profile) { $env:AWS_PROFILE = $Profile }

$trust = @{
    Version = "2012-10-17"
    Statement = @(
        @{
            Effect = "Allow"
            Principal = @{ AWS = "arn:aws:iam::${GreenAccount}:role/${GreenLambdaRole}" }
            Action = "sts:AssumeRole"
        }
    )
} | ConvertTo-Json -Depth 5 -Compress

$policy = @{
    Version = "2012-10-17"
    Statement = @(
        @{
            Effect = "Allow"
            Action = @("ses:SendEmail", "ses:SendRawEmail")
            Resource = "*"
        }
    )
} | ConvertTo-Json -Depth 5 -Compress

$trustFile = New-TemporaryFile
$policyFile = New-TemporaryFile
Set-Content -Path $trustFile -Value $trust -Encoding utf8
Set-Content -Path $policyFile -Value $policy -Encoding utf8

Write-Host "Creating IAM role $RoleName in god account $GodAccount..."
aws iam create-role --role-name $RoleName --assume-role-policy-document "file://$trustFile" 2>$null
aws iam put-role-policy --role-name $RoleName --policy-name "ses-send" --policy-document "file://$policyFile"

$arn = "arn:aws:iam::${GodAccount}:role/${RoleName}"
Write-Host "SES cross-account role: $arn"

# Green Lambda must be allowed to assume the god-account sender role.
$assumePolicy = @{
    Version = "2012-10-17"
    Statement = @(
        @{
            Effect = "Allow"
            Action = "sts:AssumeRole"
            Resource = $arn
        }
    )
} | ConvertTo-Json -Depth 5 -Compress
$assumeFile = New-TemporaryFile
Set-Content -Path $assumeFile -Value $assumePolicy -Encoding utf8

# Green member changes require markland-deploy (root cannot assume member roles).
$greenProfile = "markland-deploy"
$prevProfile = $env:AWS_PROFILE
$env:AWS_PROFILE = $greenProfile
$greenRoleArn = "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole"
$gc = aws sts assume-role --role-arn $greenRoleArn --role-session-name "ses-green-policy" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $gc.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $gc.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $gc.Credentials.SessionToken
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue
aws iam put-role-policy --role-name $GreenLambdaRole --policy-name "maliburoad-assume-ses-sender" --policy-document "file://$assumeFile" 2>$null
if ($LASTEXITCODE -eq 0) { Write-Host "Green Lambda role $GreenLambdaRole can assume $arn" }

Write-Host "Set Lambda env: SES_CROSS_ACCOUNT_ROLE_ARN=$arn"
Write-Host "SES verified domain marklandmakato.one remains in god account $GodAccount"
if ($prevProfile) { $env:AWS_PROFILE = $prevProfile } else { Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue }
Write-Host "God role policy: use -Profile default (root) if markland-deploy lacks iam:PutRolePolicy"