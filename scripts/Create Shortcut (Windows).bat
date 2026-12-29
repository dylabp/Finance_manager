@echo off
title Create Desktop Shortcut - LifeLedger
cd /d "%~dp0.."
rem Backup tool. The same thing is in the app: Settings -> System -> Desktop setup.

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "from backend.shortcuts import create_desktop_shortcut; r = create_desktop_shortcut(True); print(r['message']); [print('  ->', p) for p in r['created']]"
) else (
  python -c "from backend.shortcuts import create_desktop_shortcut; r = create_desktop_shortcut(True); print(r['message']); [print('  ->', p) for p in r['created']]"
)

echo.
pause
