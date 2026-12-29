@echo off
setlocal
set "SRC=%~dp0..\widgets\rainmeter-widget"
set "DEST=%USERPROFILE%\Documents\Rainmeter\Skins\LifeLedger"

if /I "%~1"=="--uninstall" (
  if exist "%DEST%" rmdir /s /q "%DEST%"
  echo Removed LifeLedger Rainmeter skins from "%DEST%".
  exit /b 0
)

if not exist "%SRC%" if exist "%~dp0LifeLedger" set "SRC=%~dp0LifeLedger"
if not exist "%SRC%" (
  echo Error: widgets\rainmeter-widget folder not found at "%SRC%".
  exit /b 1
)

if not exist "%USERPROFILE%\Documents\Rainmeter\Skins" (
  mkdir "%USERPROFILE%\Documents\Rainmeter\Skins"
)

xcopy /E /I /Y "%SRC%\*" "%DEST%\" >nul
echo.
echo Installed LifeLedger Rainmeter skins to:
echo   %DEST%
echo.
echo Next steps:
echo   1. Open Rainmeter -> click "Refresh all"
echo   2. Load LifeLedger\Dashboard\LifeLedgerDashboard.ini
echo      or LifeLedger\BottomBar\LifeLedgerBottomBar.ini (secondary monitor bottom strip)
echo   3. Enable "Background Only" or "Full App Window" autostart in LifeLedger Settings -> Notifications
pause
