@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
if not exist "app.py" if exist "..\app.py" cd /d "%~dp0.."

set "REPAIR=0"
set "BRANCH=main"
for %%A in (%*) do (
    if /I "%%~A"=="--repair" set "REPAIR=1"
    if /I "%%~A"=="repair" set "REPAIR=1"
    if /I "%%~A"=="-r" set "REPAIR=1"
    if /I "%%~A"=="main" set "BRANCH=main"
    if /I "%%~A"=="Beta" set "BRANCH=Beta"
    if /I "%%~A"=="ALPHA" set "BRANCH=ALPHA"
)

echo ==================================================
echo   LifeLedger Desktop Installer ^& Repair Tool (Windows)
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
        echo Note: winget not found; Git CLI is optional ^(Cloud ZIP repair still works^).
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

set "PYCMD=python"
where py >nul 2>nul && set "PYCMD=py -3"

if "!REPAIR!"=="0" (
    %PYCMD% -c "import backend.server" >nul 2>nul
    if errorlevel 1 (
        echo.
        echo WARNING: Detected a startup error in this LifeLedger copy!
        set /p "ANS=Run automatic Repair from GitHub (!BRANCH!) now? (data\ stays safe) [Y/n]: "
        if "!ANS!"=="" set "ANS=Y"
        if /I "!ANS!"=="Y" set "REPAIR=1"
    ) else (
        echo.
        set /p "ANS=LifeLedger looks healthy. Repair / force-update code from GitHub (!BRANCH!) anyway? [y/N]: "
        if /I "!ANS!"=="Y" set "REPAIR=1"
    )
)

if "!REPAIR!"=="1" (
    echo.
    echo --------------------------------------------------
    echo   Repairing LifeLedger code from GitHub ^(!BRANCH!^)
    echo   Your personal data\ folder will NOT be touched!
    echo --------------------------------------------------
    if exist "data\pulse_finance.db" (
        if not exist "data\backups" mkdir "data\backups"
        for /f %%T in ('%PYCMD% -c "import datetime;print(datetime.datetime.now().strftime('%%Y%%m%%d-%%H%%M%%S'))"') do set "TS=%%T"
        copy /Y "data\pulse_finance.db" "data\backups\pre-repair-!TS!.db" >nul
        echo Saved DB backup: data\backups\pre-repair-!TS!.db
    )
    %PYCMD% -c "import pathlib,shutil; r=pathlib.Path('.').resolve(); [shutil.rmtree(p,ignore_errors=True) for p in r.rglob('__pycache__') if 'data' not in p.parts]"
    if exist ".git" (
        where git >nul 2>nul
        if not errorlevel 1 (
            echo Updating via Git ^(origin/!BRANCH!^)...
            git -c safe.directory=* fetch origin !BRANCH!
            git -c safe.directory=* checkout -f -B !BRANCH! origin/!BRANCH!
            git -c safe.directory=* reset --hard origin/!BRANCH!
        ) else (
            call :ZIPREPAIR
        )
    ) else (
        call :ZIPREPAIR
    )
    echo Verifying LifeLedger startup import...
    %PYCMD% -c "import backend.server; print('Startup check PASSED!')"
    if errorlevel 1 (
        echo ERROR: Startup check still failed. Check the error above.
        pause
        exit /b 1
    )
    echo Repair complete! Launch LifeLedger using run.bat or the desktop shortcut.
) else (
    echo.
    echo Setup complete! Launch LifeLedger using run.bat or the desktop shortcut.
    echo ^(If LifeLedger ever fails to launch, run: scripts\install-app.bat --repair^)
)
pause
exit /b 0

:ZIPREPAIR
echo Downloading clean ZIP from GitHub ^(!BRANCH!^)...
%PYCMD% -c "import io,shutil,sys,urllib.request,zipfile; from pathlib import Path; app=Path('.').resolve(); br='!BRANCH!'; raw=urllib.request.urlopen(urllib.request.Request(f'https://codeload.github.com/dylabp/Finance_Manager/zip/refs/heads/{br}',headers={'User-Agent':'LifeLedger-Repair/6.19'}),timeout=60).read(); zf=zipfile.ZipFile(io.BytesIO(raw)); names=[n for n in zf.namelist() if not n.endswith('/')]; pref=(names[0].split('/',1)[0]+'/') if names and '/' in names[0] and all(n.startswith(names[0].split('/',1)[0]+'/') for n in names) else ''; cnt=0; [((dest:=app.joinpath(*(Path(r).parts))).parent.mkdir(parents=True,exist_ok=True), dest.write_bytes(zf.read(i)), cnt:=cnt+1) for i in zf.infolist() if not i.is_dir() and (r:=i.filename[len(pref):] if pref and i.filename.startswith(pref) else i.filename) and not Path(r).is_absolute() and '..' not in Path(r).parts and Path(r).parts[0] not in ('data','.git','__pycache__') and Path(r).name!='.env']; print(f'Restored {cnt} code files from GitHub ({br}). data/ untouched.')"
exit /b 0
