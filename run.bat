@echo off
title LifeLedger
cd /d "%~dp0"

if exist "electron-runtime\electron.exe" (
    start "" "electron-runtime\electron.exe" "electron"
    goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 app.py %*
    goto :end
)

where python >nul 2>nul
if %errorlevel%==0 (
    python app.py %*
    goto :end
)

echo Python 3 was not found. Install Python 3 from https://www.python.org/downloads/
pause

:end
