# Stop Malibu ECAPA SageMaker endpoint (maliburoad-voice-embed) to halt ~$0.23/hr billing.
# Safe: deletes endpoint only; image/ECR retained. Redeploy: deploy-voice-embed-endpoint.ps1
param(
    [string]$Profile = "markland-deploy",
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$EndpointName = "maliburoad-voice-embed"
)
$ErrorActionPreference = "Stop"
Write-Host ""
Write-Host "=== Stop ECAPA endpoint (stop billing) ===" -ForegroundColor Cyan
Write-Host "Endpoint: $EndpointName  Account: $GreenAccount"
Write-Host ""

foreach ($n in @("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE", "AWS_DEFAULT_PROFILE")) {
    Remove-Item "Env:$n" -ErrorAction SilentlyContinue
}
$env:AWS_DEFAULT_REGION = $Region

try {
    $assume = aws sts assume-role `
        --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
        --role-session-name "stop-ecapa" `
        --profile $Profile `
        --output json | ConvertFrom-Json
} catch {
    Write-Host "FAILED to assume green role. Is markland-deploy profile configured?" -ForegroundColor Red
    Write-Host $_.Exception.Message
    Read-Host "Press Enter to close"
    exit 1
}

$env:AWS_ACCESS_KEY_ID = $assume.Credentials.AccessKeyId
$env:AWS_SECRET_ACCESS_KEY = $assume.Credentials.SecretAccessKey
$env:AWS_SESSION_TOKEN = $assume.Credentials.SessionToken

$desc = aws sagemaker describe-endpoint --endpoint-name $EndpointName --region $Region 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Endpoint not found or already deleted: $EndpointName" -ForegroundColor Yellow
    Write-Host "No billing for this endpoint."
    Read-Host "Press Enter to close"
    exit 0
}

$status = aws sagemaker describe-endpoint --endpoint-name $EndpointName --region $Region --query EndpointStatus --output text
Write-Host "Current status: $status"
Write-Host "Deleting endpoint (may take 1-2 minutes)..." -ForegroundColor Yellow
aws sagemaker delete-endpoint --endpoint-name $EndpointName --region $Region
if ($LASTEXITCODE -ne 0) {
    Write-Host "Delete request failed." -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}
Write-Host "Delete requested. Waiting until gone..."
aws sagemaker wait endpoint-deleted --endpoint-name $EndpointName --region $Region 2>$null
Write-Host ""
Write-Host "DONE. Endpoint $EndpointName removed. Billing for instances stopped." -ForegroundColor Green
Write-Host "Redeploy later:"
Write-Host "  pwsh C:\dev\maliburoad\scripts\deploy-voice-embed-endpoint.ps1 -SkipBuild"
Write-Host ""
Read-Host "Press Enter to close"
