[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$CredentialPath = Join-Path $env:LOCALAPPDATA "SmartWarehouse\credentials\firebase-service-account.json"
if (-not (Test-Path -LiteralPath $CredentialPath -PathType Leaf)) {
    throw "Firebase key not found. Run Start-WMS.cmd once on this PC first."
}

# Render accepts this as a Secret Environment Variable. The key is copied to
# the clipboard, never printed in the terminal and never written to the repo.
$EncodedKey = [Convert]::ToBase64String([System.IO.File]::ReadAllBytes($CredentialPath))
Set-Clipboard -Value $EncodedKey
Write-Host "Firebase secret copied to the clipboard." -ForegroundColor Green
Write-Host "In Render, add it as FIREBASE_SERVICE_ACCOUNT_BASE64 and choose Secret." -ForegroundColor Yellow
Write-Host "Do not paste it into GitHub, a text file, or this chat." -ForegroundColor Yellow
