[CmdletBinding()]
param(
    [string]$ProjectId,
    [string]$Region = "europe-west1",
    [string]$ServiceName = "smart-warehouse"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$CredentialDirectory = Join-Path $env:LOCALAPPDATA "SmartWarehouse\credentials"
$SecurityConfigPath = Join-Path $CredentialDirectory "security.env"

function Get-DotEnvValue {
    param([string]$Path, [string]$Name)
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $escapedName = [Regex]::Escape($Name)
    $line = Get-Content -LiteralPath $Path |
        Where-Object { $_ -match "^\s*$escapedName\s*=" } |
        Select-Object -Last 1
    if (-not $line) { return $null }
    return ($line -replace "^\s*$escapedName\s*=", "").Trim().Trim('"').Trim("'")
}

function Require-Value {
    param([string]$Name)
    $value = Get-DotEnvValue -Path $SecurityConfigPath -Name $Name
    if (-not $value) {
        throw "Missing $Name in $SecurityConfigPath. Run Start-WMS.cmd once on this PC first."
    }
    return $value
}

function Set-CloudSecret {
    param([string]$Name, [string]$Value)
    & gcloud secrets describe $Name --project $ProjectId 2>$null
    if ($LASTEXITCODE -ne 0) {
        & gcloud secrets create $Name --replication-policy automatic --project $ProjectId | Out-Null
    }
    # The value is passed through standard input and is never printed.
    $Value | & gcloud secrets versions add $Name --data-file=- --project $ProjectId | Out-Null
}

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    throw "Google Cloud CLI is required. Install it from https://cloud.google.com/sdk/docs/install"
}

if (-not $ProjectId) { $ProjectId = Read-Host "Firebase / Google Cloud project ID" }
if (-not $ProjectId) { throw "A project ID is required." }

Write-Host "Signing in to Google Cloud if needed..." -ForegroundColor Cyan
& gcloud auth login
if ($LASTEXITCODE -ne 0) { throw "Google Cloud sign-in failed." }

& gcloud config set project $ProjectId | Out-Null
& gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com --project $ProjectId
if ($LASTEXITCODE -ne 0) { throw "Cloud services could not be enabled." }

$RunnerId = "smart-warehouse-runner"
$RunnerEmail = "$RunnerId@$ProjectId.iam.gserviceaccount.com"
& gcloud iam service-accounts describe $RunnerEmail --project $ProjectId 2>$null
if ($LASTEXITCODE -ne 0) {
    & gcloud iam service-accounts create $RunnerId --display-name "Smart Warehouse Cloud Run" --project $ProjectId | Out-Null
}
& gcloud projects add-iam-policy-binding $ProjectId --member "serviceAccount:$RunnerEmail" --role "roles/datastore.user" --quiet | Out-Null

Write-Host "Saving application secrets securely..." -ForegroundColor Cyan
$SecretValues = @{
    "smart-warehouse-qr-secret" = Require-Value "WMS_QR_SECRET"
    "smart-warehouse-api-key" = Require-Value "WMS_API_KEY"
    "smart-warehouse-session-secret" = Require-Value "WMS_SESSION_SECRET"
    "smart-warehouse-admin-username" = Require-Value "WMS_ADMIN_USERNAME"
    "smart-warehouse-admin-password" = Require-Value "WMS_ADMIN_PASSWORD"
}
foreach ($entry in $SecretValues.GetEnumerator()) { Set-CloudSecret -Name $entry.Key -Value $entry.Value }

$SecretBindings = "WMS_QR_SECRET=smart-warehouse-qr-secret:latest," +
    "WMS_API_KEY=smart-warehouse-api-key:latest," +
    "WMS_SESSION_SECRET=smart-warehouse-session-secret:latest," +
    "WMS_ADMIN_USERNAME=smart-warehouse-admin-username:latest," +
    "WMS_ADMIN_PASSWORD=smart-warehouse-admin-password:latest"

Write-Host "Deploying Smart Warehouse to Cloud Run..." -ForegroundColor Cyan
& gcloud run deploy $ServiceName `
    --source $ProjectRoot `
    --project $ProjectId `
    --region $Region `
    --service-account $RunnerEmail `
    --allow-unauthenticated `
    --port 8080 `
    --set-env-vars "WMS_ENV=production,WMS_BACKEND=firebase,WMS_COOKIE_SECURE=true" `
    --set-secrets $SecretBindings
if ($LASTEXITCODE -ne 0) { throw "Cloud Run deployment failed." }

$Url = (& gcloud run services describe $ServiceName --project $ProjectId --region $Region --format "value(status.url)").Trim()
Write-Host ""
Write-Host "Smart Warehouse is online:" -ForegroundColor Green
Write-Host $Url -ForegroundColor Green
Write-Host "Open the URL and sign in using admin-login.txt on this PC." -ForegroundColor Yellow
