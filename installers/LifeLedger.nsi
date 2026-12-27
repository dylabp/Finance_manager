; NSIS Installer Script for LifeLedger (Windows 10 / 11)
; Builds: dist\LifeLedger-Setup.exe
; Installs per-user (no admin required) and preserves data\ on upgrades and uninstall!
; Uses electron\icon.ico + optional bundled electron-runtime\ for real Windows taskbar pinning & icon!

!include "MUI2.nsh"
!include "LogicLib.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "8.2.125"
!endif

!define MUI_ICON "..\electron\icon.ico"
!define MUI_UNICON "..\electron\icon.ico"

Name "LifeLedger ${APP_VERSION}"
OutFile "..\dist\LifeLedger-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\LifeLedger"
InstallDirRegKey HKCU "Software\LifeLedger" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchLifeLedger
!define MUI_FINISHPAGE_RUN_TEXT "Launch LifeLedger now"
!insertmacro MUI_PAGE_FINISH

Function LaunchLifeLedger
  !ifdef HAS_ELECTRON_RUNTIME
    Exec '"$INSTDIR\electron-runtime\electron.exe" "$INSTDIR\electron"'
  !else
    Exec '"$INSTDIR\run.bat"'
  !endif
FunctionEnd

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Section "LifeLedger" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"

  ; Copy app files (data/ is never packaged or overwritten!)
  File "..\app.py"
  File "..\run.bat"
  File "..\run.sh"
  File "..\install-app.bat"
  File "..\install-app.sh"
  File "..\requirements.txt"
  File "..\setup-garmin.bat"
  File "..\setup-garmin.sh"
  File "..\Create Shortcut (Windows).bat"
  File "..\Create Shortcut (Linux KDE Plasma).sh"
  File "..\install-shortcut.sh"
  File "..\lifeledger.desktop"
  File "..\README.md"
  File "..\package_clean.py"

  SetOutPath "$INSTDIR\backend"
  File /r /x "__pycache__" /x "*.pyc" "..\backend\*.*"

  SetOutPath "$INSTDIR\static"
  File /r "..\static\*.*"

  SetOutPath "$INSTDIR\mobile"
  File /r "..\mobile\*.*"

  SetOutPath "$INSTDIR\electron"
  File /r "..\electron\*.*"

  SetOutPath "$INSTDIR\sample_data"
  File /r /x "__pycache__" /x "*.pyc" "..\sample_data\*.*"

  !ifdef HAS_ELECTRON_RUNTIME
    SetOutPath "$INSTDIR\electron-runtime"
    File /r "..\electron-runtime\*.*"
  !endif

  ; Hidden VBS launcher fallback (no flashing console window when Electron isn't bundled)
  FileOpen $1 "$INSTDIR\Launch LifeLedger.vbs" w
  FileWrite $1 'Set WshShell = CreateObject("WScript.Shell")$\r$\n'
  FileWrite $1 'WshShell.CurrentDirectory = "$INSTDIR"$\r$\n'
  FileWrite $1 'WshShell.Run Chr(34) & "$INSTDIR\run.bat" & Chr(34), 0, False$\r$\n'
  FileClose $1

  ; Create uninstaller & Add/Remove Programs entry (with real icon!)
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\LifeLedger" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "DisplayName" "LifeLedger"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "DisplayIcon" "$INSTDIR\electron\icon.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "Publisher" "LifeLedger Personal Project"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "NoRepair" 1

  ; Start Menu & Desktop shortcuts with REAL LifeLedger icon (never defaults to Chrome!)
  CreateDirectory "$SMPROGRAMS\LifeLedger"
  SetOutPath "$INSTDIR"
  !ifdef HAS_ELECTRON_RUNTIME
    CreateShortCut "$SMPROGRAMS\LifeLedger\LifeLedger.lnk" "$INSTDIR\electron-runtime\electron.exe" '"$INSTDIR\electron"' "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
    CreateShortCut "$DESKTOP\LifeLedger.lnk" "$INSTDIR\electron-runtime\electron.exe" '"$INSTDIR\electron"' "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
  !else
    CreateShortCut "$SMPROGRAMS\LifeLedger\LifeLedger.lnk" "wscript.exe" '"$INSTDIR\Launch LifeLedger.vbs"' "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
    CreateShortCut "$DESKTOP\LifeLedger.lnk" "wscript.exe" '"$INSTDIR\Launch LifeLedger.vbs"' "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
  !endif
  CreateShortCut "$SMPROGRAMS\LifeLedger\Uninstall LifeLedger.lnk" "$INSTDIR\Uninstall.exe" "" "$INSTDIR\electron\icon.ico" 0

  ; Auto-offer Python 3 + Git CLI install via winget if missing
  nsExec::ExecToStack 'cmd /c where py >nul 2>&1 || where python >nul 2>&1'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_ICONQUESTION|MB_YESNO "Python 3 was not detected in PATH.$\r$\n$\r$\nRun install-app.bat now to auto-install Python 3.12 and Git CLI via winget?" IDYES do_auto_deps IDNO skip_auto_deps
    do_auto_deps:
      ExecWait 'cmd /c "$INSTDIR\install-app.bat"'
    skip_auto_deps:
  ${EndIf}
  nsExec::ExecToStack 'cmd /c where git >nul 2>&1'
  Pop $1
  ${If} $1 != 0
    ${If} $0 == 0
      MessageBox MB_ICONQUESTION|MB_YESNO "Git CLI was not detected (optional, enables Git-based Auto Updater).$\r$\n$\r$\nInstall Git CLI via winget now?" IDYES do_auto_git IDNO skip_auto_git
      do_auto_git:
        ExecWait 'cmd /c winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements'
      skip_auto_git:
    ${EndIf}
  ${EndIf}
SectionEnd

Section "Uninstall"
  ; Remove program files ONLY — keep $INSTDIR\data\ SAFE!
  Delete "$INSTDIR\app.py"
  Delete "$INSTDIR\run.bat"
  Delete "$INSTDIR\run.sh"
  Delete "$INSTDIR\install-app.bat"
  Delete "$INSTDIR\install-app.sh"
  Delete "$INSTDIR\requirements.txt"
  Delete "$INSTDIR\Launch LifeLedger.vbs"
  Delete "$INSTDIR\setup-garmin.bat"
  Delete "$INSTDIR\setup-garmin.sh"
  Delete "$INSTDIR\Create Shortcut (Windows).bat"
  Delete "$INSTDIR\Create Shortcut (Linux KDE Plasma).sh"
  Delete "$INSTDIR\install-shortcut.sh"
  Delete "$INSTDIR\lifeledger.desktop"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\package_clean.py"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir /r "$INSTDIR\backend"
  RMDir /r "$INSTDIR\static"
  RMDir /r "$INSTDIR\mobile"
  RMDir /r "$INSTDIR\electron"
  RMDir /r "$INSTDIR\electron-runtime"
  RMDir /r "$INSTDIR\sample_data"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\LifeLedger.lnk"
  RMDir /r "$SMPROGRAMS\LifeLedger"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger"
  DeleteRegKey HKCU "Software\LifeLedger"
SectionEnd
