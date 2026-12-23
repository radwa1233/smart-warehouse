[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location -LiteralPath $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$ResetTool = Join-Path $ProjectRoot "tools\reset_firebase.py"
$ConfirmationPhrase = "RESET-WAREHOUSE-DATA"

Write-Host ""
Write-Host "Smart Warehouse - Firebase data reset" -ForegroundColor Cyan
Write-Host "Users and administrator login will be preserved." -ForegroundColor Green
Write-Host "A backup will be created before any warehouse data is deleted." -ForegroundColor Green
Write-Host ""

if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
    throw "Python environment is missing. Run Start-WMS.cmd once, close the server, then try again."
}
if (-not (Test-Path -LiteralPath $ResetTool -PathType Leaf)) {
    throw "The reset tool is missing from this project copy."
}

Write-Host "Checking the Firebase data that would be reset..." -ForegroundColor Yellow
& $VenvPython $ResetTool
if ($LASTEXITCODE -ne 0) {
    throw "Firebase could not be inspected. No data was changed."
}

Write-Host ""
Write-Host "This will reset products, QR labels, boxes, movements, locations, and warehouse settings." -ForegroundColor Yellow
Write-Host "It will NOT delete users or the administrator account." -ForegroundColor Green
$Answer = Read-Host "Type $ConfirmationPhrase to continue, or press Enter to cancel"
if ($Answer -cne $ConfirmationPhrase) {
    Write-Host "Reset cancelled. No data was changed." -ForegroundColor Cyan
    exit 0
}

Write-Host ""
Write-Host "Creating the backup and resetting Firebase..." -ForegroundColor Yellow
& $VenvPython $ResetTool --apply --confirm $ConfirmationPhrase
if ($LASTEXITCODE -ne 0) {
    throw "Firebase reset failed. Review the error above."
}

Write-Host ""
Write-Host "Done. Start the warehouse again with Start-WMS.cmd." -ForegroundColor Green
