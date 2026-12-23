[CmdletBinding()]
param(
    [string]$ServiceAccountPath
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location -LiteralPath $ProjectRoot

function New-SecureToken {
    param([int]$ByteCount = 48)

    $bytes = New-Object byte[] $ByteCount
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generator.GetBytes($bytes)
    }
    finally {
        $generator.Dispose()
    }
    return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

function Get-DotEnvValue {
    param(
        [string]$Path,
        [string]$Name
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        return $null
    }
    $escapedName = [Regex]::Escape($Name)
    $line = Get-Content -LiteralPath $Path |
        Where-Object { $_ -match "^\s*$escapedName\s*=" } |
        Select-Object -Last 1
    if (-not $line) {
        return $null
    }
    return ($line -replace "^\s*$escapedName\s*=", "").Trim().Trim('"').Trim("'")
}

function Select-ServiceAccountFile {
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = "Select the Firebase service account JSON file"
    $dialog.Filter = "JSON files (*.json)|*.json"
    $dialog.Multiselect = $false
    $dialog.RestoreDirectory = $true
    if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) {
        throw "Firebase setup was cancelled. Run Start-WMS.cmd again and select the JSON key."
    }
    return $dialog.FileName
}

function Assert-ServiceAccountFile {
    param([string]$Path)

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "The selected Firebase key file does not exist."
    }
    try {
        $credential = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
    }
    catch {
        throw "The selected file is not valid JSON."
    }
    $required = @("type", "project_id", "private_key_id", "private_key", "client_email", "token_uri")
    foreach ($property in $required) {
        if (-not $credential.$property) {
            throw "The selected JSON is not a complete Firebase service account key."
        }
    }
    if ($credential.type -ne "service_account") {
        throw "The selected JSON is not a Firebase service account key."
    }
}

function Protect-LocalPath {
    param([string]$Path)

    try {
        $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        & icacls.exe $Path /inheritance:r /grant:r "${identity}:F" | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Windows could not restrict permissions for $Path."
        }
    }
    catch {
        Write-Warning "Windows could not restrict permissions for $Path."
    }
}

Write-Host ""
Write-Host "Smart Warehouse - secure Firebase setup" -ForegroundColor Cyan
Write-Host "The Firebase key will stay outside the project." -ForegroundColor DarkGray

$CredentialDirectory = Join-Path $env:LOCALAPPDATA "SmartWarehouse\credentials"
$CredentialPath = Join-Path $CredentialDirectory "firebase-service-account.json"
New-Item -ItemType Directory -Path $CredentialDirectory -Force | Out-Null

if ($ServiceAccountPath) {
    $SelectedCredentialPath = [System.IO.Path]::GetFullPath($ServiceAccountPath)
}
elseif (Test-Path -LiteralPath $CredentialPath -PathType Leaf) {
    $SelectedCredentialPath = $CredentialPath
}
else {
    Write-Host "First run: choose serviceAccountKey.json from the original project." -ForegroundColor Yellow
    $SelectedCredentialPath = Select-ServiceAccountFile
}

Assert-ServiceAccountFile -Path $SelectedCredentialPath
if ([System.IO.Path]::GetFullPath($SelectedCredentialPath) -ne [System.IO.Path]::GetFullPath($CredentialPath)) {
    Copy-Item -LiteralPath $SelectedCredentialPath -Destination $CredentialPath -Force
}
Protect-LocalPath -Path $CredentialPath

$EnvPath = Join-Path $ProjectRoot ".env"
$SecurityConfigPath = Join-Path $CredentialDirectory "security.env"
$AdminLoginPath = Join-Path $CredentialDirectory "admin-login.txt"
$QrSecret = Get-DotEnvValue -Path $EnvPath -Name "WMS_QR_SECRET"
$ApiKey = Get-DotEnvValue -Path $EnvPath -Name "WMS_API_KEY"
$SessionSecret = Get-DotEnvValue -Path $EnvPath -Name "WMS_SESSION_SECRET"
$AdminUsername = Get-DotEnvValue -Path $EnvPath -Name "WMS_ADMIN_USERNAME"
$AdminPassword = Get-DotEnvValue -Path $EnvPath -Name "WMS_ADMIN_PASSWORD"
if (-not $QrSecret) {
    $QrSecret = Get-DotEnvValue -Path $SecurityConfigPath -Name "WMS_QR_SECRET"
}
if (-not $ApiKey) {
    $ApiKey = Get-DotEnvValue -Path $SecurityConfigPath -Name "WMS_API_KEY"
}
if (-not $SessionSecret) {
    $SessionSecret = Get-DotEnvValue -Path $SecurityConfigPath -Name "WMS_SESSION_SECRET"
}
if (-not $AdminUsername) {
    $AdminUsername = Get-DotEnvValue -Path $SecurityConfigPath -Name "WMS_ADMIN_USERNAME"
}
if (-not $AdminPassword) {
    $AdminPassword = Get-DotEnvValue -Path $SecurityConfigPath -Name "WMS_ADMIN_PASSWORD"
}

if (-not $QrSecret -or $QrSecret.Length -lt 16 -or $QrSecret -match "replace-with") {
    $QrSecret = New-SecureToken
}
if (-not $ApiKey -or $ApiKey.Length -lt 16 -or $ApiKey -match "replace-with") {
    $ApiKey = New-SecureToken
}
if (-not $SessionSecret -or $SessionSecret.Length -lt 16 -or $SessionSecret -match "replace-with") {
    $SessionSecret = New-SecureToken
}
if (-not $AdminUsername -or $AdminUsername -notmatch "^[a-zA-Z0-9._-]{3,32}$") {
    $AdminUsername = "admin"
}
$AdminCredentialsCreated = $false
if (-not $AdminPassword -or $AdminPassword.Length -lt 8 -or $AdminPassword -match "replace-with") {
    $AdminPassword = New-SecureToken -ByteCount 18
    $AdminCredentialsCreated = $true
}

$SecurityText = @"
WMS_QR_SECRET=$QrSecret
WMS_API_KEY=$ApiKey
WMS_SESSION_SECRET=$SessionSecret
WMS_ADMIN_USERNAME=$AdminUsername
WMS_ADMIN_PASSWORD=$AdminPassword
"@
Set-Content -LiteralPath $SecurityConfigPath -Value $SecurityText -Encoding UTF8
Protect-LocalPath -Path $SecurityConfigPath

$AdminLoginText = @"
Smart Warehouse administrator login
Username: $AdminUsername
Password: $AdminPassword

Keep this file private. It is stored outside the project.
"@
Set-Content -LiteralPath $AdminLoginPath -Value $AdminLoginText -Encoding UTF8
Protect-LocalPath -Path $AdminLoginPath

$CredentialForEnv = $CredentialPath.Replace("\", "/")
$EnvironmentText = @"
WMS_ENV=production
WMS_HOST=0.0.0.0
WMS_PORT=5000
WMS_THREADS=8
WMS_BACKEND=firebase
FIREBASE_SERVICE_ACCOUNT=$CredentialForEnv
WMS_SERVER_URL=http://127.0.0.1:5000
"@
Set-Content -LiteralPath $EnvPath -Value $EnvironmentText -Encoding UTF8
Protect-LocalPath -Path $EnvPath

# Secrets are inherited by the server process but are never written inside the
# project. The persistent copies remain in the protected user credentials folder.
$env:WMS_ENV = "production"
$env:WMS_HOST = "0.0.0.0"
$env:WMS_PORT = "5000"
$env:WMS_THREADS = "8"
$env:WMS_BACKEND = "firebase"
$env:FIREBASE_SERVICE_ACCOUNT = $CredentialPath
$env:WMS_QR_SECRET = $QrSecret
$env:WMS_API_KEY = $ApiKey
$env:WMS_SESSION_SECRET = $SessionSecret
$env:WMS_ADMIN_USERNAME = $AdminUsername
$env:WMS_ADMIN_PASSWORD = $AdminPassword
$env:WMS_SYNC_ADMIN_PASSWORD = "1"
$env:WMS_SERVER_URL = "http://127.0.0.1:5000"

$VenvDirectory = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvDirectory "Scripts\python.exe"
$EnvironmentReady = $false
if (Test-Path -LiteralPath $VenvPython -PathType Leaf) {
    & $VenvPython -m pip --version 2>$null
    $EnvironmentReady = ($LASTEXITCODE -eq 0)
}

if (-not $EnvironmentReady) {
    Write-Host "Creating a clean Python environment..." -ForegroundColor Cyan
    if (Test-Path -LiteralPath $VenvDirectory) {
        Remove-Item -LiteralPath $VenvDirectory -Recurse -Force
    }

    $EnvironmentCreated = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        # Prefer versions currently supported by all Firebase dependencies.
        # This also avoids a broken system Python from poisoning the local venv.
        foreach ($VersionArgument in @("-3.13", "-3.12", "-3.11", "-3.10")) {
            & py $VersionArgument -c "import sys; raise SystemExit(0)" 2>$null
            if ($LASTEXITCODE -ne 0) {
                continue
            }
            Write-Host "Using Python $($VersionArgument.TrimStart('-'))..." -ForegroundColor DarkGray
            & py $VersionArgument -m venv $VenvDirectory
            if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
                & $VenvPython -m pip --version 2>$null
                if ($LASTEXITCODE -eq 0) {
                    $EnvironmentCreated = $true
                    break
                }
            }
            if (Test-Path -LiteralPath $VenvDirectory) {
                Remove-Item -LiteralPath $VenvDirectory -Recurse -Force
            }
        }
    }

    if (-not $EnvironmentCreated -and (Get-Command python -ErrorAction SilentlyContinue)) {
        & python -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 13) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            & python -m venv $VenvDirectory
            if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
                & $VenvPython -m pip --version 2>$null
                $EnvironmentCreated = ($LASTEXITCODE -eq 0)
            }
        }
    }

    if (-not $EnvironmentCreated) {
        throw "A working Python 3.10-3.13 installation with pip was not found. Install Python 3.13 with pip enabled, then run Start-WMS.cmd again."
    }
}

Write-Host "Installing or checking dependencies..." -ForegroundColor Cyan
& $VenvPython -m pip install --disable-pip-version-check -r (Join-Path $ProjectRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Python dependencies could not be installed."
}

$LogDirectory = Join-Path $env:LOCALAPPDATA "SmartWarehouse\logs"
New-Item -ItemType Directory -Path $LogDirectory -Force | Out-Null
$OutputLog = Join-Path $LogDirectory "server-output.log"
$ErrorLog = Join-Path $LogDirectory "server-error.log"

Write-Host "Connecting to Firebase and starting the server..." -ForegroundColor Cyan
$ServerProcess = Start-Process `
    -FilePath $VenvPython `
    -ArgumentList "main_server.py" `
    -WorkingDirectory $ProjectRoot `
    -RedirectStandardOutput $OutputLog `
    -RedirectStandardError $ErrorLog `
    -PassThru

$HealthUri = "http://127.0.0.1:5000/api/health"
$Ready = $false
$FirestoreError = $null
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    Start-Sleep -Seconds 1
    $ServerProcess.Refresh()
    if ($ServerProcess.HasExited) {
        break
    }
    $Health = $null
    try {
        $Health = Invoke-RestMethod -Uri $HealthUri -TimeoutSec 2
    }
    catch {
        # The server is still starting up (connection refused). Keep polling.
        continue
    }
    if (
        $Health.status -eq "ok" -and
        $Health.backend -eq "firebase" -and
        $Health.firebase_connected -eq $true -and
        $Health.auth_required -eq $true
    ) {
        $Ready = $true
        break
    }
    if ($Health.backend -eq "firebase" -and $Health.firebase_connected -eq $false) {
        # Real Firestore error (bad key, wrong project, no permissions) -
        # stop polling immediately instead of waiting out the full timeout.
        $FirestoreError = $Health.firebase_error
        break
    }
    if ($Health.backend -eq "firebase" -and $Health.auth_required -eq $false) {
        $FirestoreError = "No active administrator account is configured."
        break
    }
}

if (-not $Ready) {
    Write-Host ""
    Write-Host "The server could not connect to Firebase." -ForegroundColor Red
    if ($FirestoreError) {
        Write-Host "Firestore error: $FirestoreError" -ForegroundColor Red
    }
    if (Test-Path -LiteralPath $ErrorLog) {
        Get-Content -LiteralPath $ErrorLog -Tail 30
    }
    throw "Check the Firebase project, Firestore database, key permissions, and internet connection."
}

Write-Host ""
Write-Host "Firebase is connected and the WMS is ready." -ForegroundColor Green
Write-Host "Dashboard: http://127.0.0.1:5000" -ForegroundColor Green
Write-Host "Login username: $AdminUsername" -ForegroundColor Green
Write-Host "Login details: $AdminLoginPath" -ForegroundColor DarkGray
if ($AdminCredentialsCreated) {
    try {
        Set-Clipboard -Value $AdminPassword
        Write-Host "First-login password copied to the clipboard. Paste it with Ctrl+V." -ForegroundColor Yellow
    }
    catch {
        Write-Host "Open the login details file to get the first-login password." -ForegroundColor Yellow
    }
}
Write-Host "Keep this window open. Press Ctrl+C to stop the server." -ForegroundColor DarkGray
Start-Process "http://127.0.0.1:5000"

try {
    Wait-Process -Id $ServerProcess.Id
}
finally {
    $ServerProcess.Refresh()
    if (-not $ServerProcess.HasExited) {
        Stop-Process -Id $ServerProcess.Id -Force
    }
}
