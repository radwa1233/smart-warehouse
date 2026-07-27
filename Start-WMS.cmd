@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Setup-Firebase.ps1"
if errorlevel 1 (
    echo.
    echo Setup or startup failed. Review the error above.
    pause
)
