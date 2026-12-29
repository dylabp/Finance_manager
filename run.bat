@echo off
cd /d "%~dp0"

if exist "electron-runtime\LifeLedger.exe" (
    start "" "electron-runtime\LifeLedger.exe"
    exit /b 0
)

if exist "electron-runtime\electron.exe" (
    start "" "electron-runtime\electron.exe" "electron"
    exit /b 0
)

where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 app.py %*
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw app.py %*
    exit /b 0
)

if exist "scripts\LifeLedger.vbs" (
    start "" wscript.exe "scripts\LifeLedger.vbs"
    exit /b 0
)

where py >nul 2>nul
if %errorlevel%==0 (
    start "" /B py -3 app.py %*
    exit /b 0
)

where python >nul 2>nul
if %errorlevel%==0 (
    start "" /B python app.py %*
    exit /b 0
)

if exist "scripts\install-app.bat" (
    echo Python 3 was not found. Running scripts\install-app.bat to install Python 3 and Git CLI...
    call scripts\install-app.bat
    exit /b %errorlevel%
)
echo Python 3 was not found. Install Python 3 from https://www.python.org/downloads/
pause
