# Upload a source asset to maliburoad-creatives-source via presigned PUT URL.
param(
    [Parameter(Mandatory = $true)]
    [string]$File,
    [string]$Key,
    [string]$ApiUrl = "https://api.montgomerymarkland.com",
    [string]$ContentType
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $File)) {
    throw "File not found: $File"
}

if (-not $Key) {
    $Key = "uploads/$(Get-Date -Format 'yyyy/MM')/$(Split-Path $File -Leaf)"
}

if (-not $ContentType) {
    switch ([System.IO.Path]::GetExtension($File).ToLower()) {
        ".png" { $ContentType = "image/png" }
        ".jpg" { $ContentType = "image/jpeg" }
        ".jpeg" { $ContentType = "image/jpeg" }
        ".webp" { $ContentType = "image/webp" }
        ".mp4" { $ContentType = "video/mp4" }
        default { $ContentType = "application/octet-stream" }
    }
}

$encodedKey = [System.Uri]::EscapeDataString($Key)
$encodedType = [System.Uri]::EscapeDataString($ContentType)
$url = "$ApiUrl/creative/upload-url?key=$encodedKey&content_type=$encodedType"

Write-Host "Requesting presigned upload URL for s3://maliburoad-creatives-source/$Key ..."
$presign = Invoke-RestMethod -Uri $url -Method Get
$uploadUrl = $presign.upload_url

Write-Host "Uploading $File ..."
$bytes = [System.IO.File]::ReadAllBytes((Resolve-Path $File))
Invoke-WebRequest -Uri $uploadUrl -Method Put -Body $bytes -ContentType $ContentType | Out-Null

Write-Host "Uploaded to key: $($presign.key)"
Write-Host "Create a job: POST $ApiUrl/creative/jobs with source_asset_key=$($presign.key)"