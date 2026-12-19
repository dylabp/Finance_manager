@echo off
title Dylan's super awesome amazing tracker
cd /d "%~dp0"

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
