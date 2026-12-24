@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==================================================
echo   LifeLedger Desktop Installer (Windows)
echo ==================================================

where py >nul 2>nul
if %errorlevel% neq 0 (
    where python >nul 2>nul
    if %errorlevel% neq 0 (
        echo Python 3 not found. Attempting auto-install via winget...
        where winget >nul 2>nul
        if %errorlevel%==0 (
            winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
        ) else (
            echo ERROR: winget not found. Install Python 3.12+ from https://www.python.org/downloads/ ^(check "Add python.exe to PATH"^).
            pause
            exit /b 1
        )
    )
)

where git >nul 2>nul
if %errorlevel% neq 0 (
    echo Git CLI not found. Attempting auto-install via winget...
    where winget >nul 2>nul
    if %errorlevel%==0 (
        winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
    ) else (
        echo Note: winget not found; Git CLI is optional ^(Cloud ZIP updater still works^).
    )
)

if exist "requirements.txt" (
    findstr /R "^[A-Za-z0-9]" requirements.txt >nul 2>nul
    if %errorlevel%==0 (
        where py >nul 2>nul && py -3 -m pip install -r requirements.txt
        if %errorlevel% neq 0 (
            where python >nul 2>nul && python -m pip install -r requirements.txt
        )
    )
)

echo.
echo Setup complete! Launch LifeLedger using run.bat or the desktop shortcut.
pause
