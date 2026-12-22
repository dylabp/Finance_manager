@echo off
title Build LifeLedger Windows Installer (.exe)
cd /d "%~dp0.."

if not exist dist mkdir dist

where makensis >nul 2>nul
if %errorlevel% neq 0 (
  echo NSIS (makensis) was not found!
  echo Install it free via:  winget install NSIS.NSIS
  echo (Or push a v* tag on GitHub to build LifeLedger-Setup.exe automatically!)
  pause
  exit /b 1
)

makensis installers\LifeLedger.nsi
if %errorlevel% neq 0 (
  echo Build failed!
  pause
  exit /b 1
)

echo.
echo Built installer: dist\LifeLedger-Setup.exe
pause
