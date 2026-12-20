@echo off
title Create Desktop Shortcut - Dylan's Tracker
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "from backend.shortcuts import create_desktop_shortcut; r = create_desktop_shortcut(True); print(r['message']); [print('  ->', p) for p in r['created']]"
) else (
  python -c "from backend.shortcuts import create_desktop_shortcut; r = create_desktop_shortcut(True); print(r['message']); [print('  ->', p) for p in r['created']]"
)

echo.
pause
