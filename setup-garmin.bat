@echo off
title Install Garmin Connect Sync Support
echo Installing optional 'garminconnect' Python package for Dylan's super awesome amazing tracker...
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m pip install --upgrade garminconnect
    goto :done
)

where python >nul 2>nul
if %errorlevel%==0 (
    python -m pip install --upgrade garminconnect
    goto :done
)

echo Python 3 was not found. Please install Python 3 from https://www.python.org/downloads/
pause
exit /b 1

:done
echo.
if %errorlevel%==0 (
    echo Done! Restart Dylan's super awesome amazing tracker and open:
    echo   Running Log -^> Import GPS -^> Garmin Connect Direct Sync
) else (
    echo Install failed. Check your internet connection or try running as administrator.
)
pause
