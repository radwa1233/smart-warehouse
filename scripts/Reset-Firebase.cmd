@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Reset-Firebase.ps1"
if errorlevel 1 (
    echo.
    echo Firebase reset did not complete. Review the error above.
)
pause
