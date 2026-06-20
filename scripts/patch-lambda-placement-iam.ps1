# Add green SM placement/* read to maliburoad-lambda-role without full deploy.
param(
    [string]$GreenAccount = "371397508650",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "markland-deploy" })
)

$ErrorActionPreference = "Stop"
$Region = "us-east-1"
if ($Profile) { $env:AWS_PROFILE = $Profile }
$creds = aws sts assume-role --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" --role-session-name "patch-placement-iam" --output json | ConvertFrom-Json
$env:AWS_ACCESS_KEY_ID = $creds.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $creds.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $creds.Credentials.SessionToken
Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue

$doc = aws iam get-role-policy --role-name maliburoad-lambda-role --policy-name maliburoad-data-access --output json | ConvertFrom-Json
$policy = $doc.PolicyDocument | ConvertTo-Json -Depth 10 -Compress
if ($policy -notmatch "placement") {
    $policyObj = $doc.PolicyDocument
    $sm = $policyObj.Statement | Where-Object { $_.Action -contains "secretsmanager:GetSecretValue" }
    if ($sm) {
        $sm.Resource += "arn:aws:secretsmanager:${Region}:${GreenAccount}:secret:maliburoad/placement/*"
    }
    $newDoc = $policyObj | ConvertTo-Json -Depth 10 -Compress
    aws iam put-role-policy --role-name maliburoad-lambda-role --policy-name maliburoad-data-access --policy-document $newDoc
    Write-Host "Patched maliburoad-data-access with placement/* SM"
} else {
    Write-Host "Placement SM already in policy"
}