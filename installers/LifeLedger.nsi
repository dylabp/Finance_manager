; NSIS Installer Script for LifeLedger (Windows 10 / 11)
; Builds: dist\LifeLedger-Setup.exe
; Installs per-user (no admin required) and preserves data\ on upgrades and uninstall!

!include "MUI2.nsh"
!include "LogicLib.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "2.1.2"
!endif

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
!define MUI_FINISHPAGE_RUN "$INSTDIR\run.bat"
!define MUI_FINISHPAGE_RUN_TEXT "Launch LifeLedger now"
!insertmacro MUI_PAGE_FINISH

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

  SetOutPath "$INSTDIR\electron"
  File /r "..\electron\*.*"

  SetOutPath "$INSTDIR\sample_data"
  File /r /x "__pycache__" /x "*.pyc" "..\sample_data\*.*"

  ; Create uninstaller & Add/Remove Programs entry
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\LifeLedger" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "DisplayName" "LifeLedger"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "Publisher" "LifeLedger Personal Project"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger" "NoRepair" 1

  ; Start Menu & Desktop shortcuts (minimized console window)
  CreateDirectory "$SMPROGRAMS\LifeLedger"
  SetOutPath "$INSTDIR"
  CreateShortCut "$SMPROGRAMS\LifeLedger\LifeLedger.lnk" "$INSTDIR\run.bat" "" "" 0 SW_SHOWMINNOACTIVE "" "LifeLedger Personal Life Hub"
  CreateShortCut "$SMPROGRAMS\LifeLedger\Uninstall LifeLedger.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortCut "$DESKTOP\LifeLedger.lnk" "$INSTDIR\run.bat" "" "" 0 SW_SHOWMINNOACTIVE "" "LifeLedger Personal Life Hub"

  ; Gentle Python check
  nsExec::ExecToStack 'cmd /c where py >nul 2>&1 || where python >nul 2>&1'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_ICONINFORMATION|MB_OK "LifeLedger is installed!$\r$\n$\r$\nPython 3 was not detected in PATH yet. Install Python 3.12+ from https://www.python.org/downloads/ (check 'Add python.exe to PATH') before launching LifeLedger."
  ${EndIf}
SectionEnd

Section "Uninstall"
  ; Remove program files ONLY — keep $INSTDIR\data\ SAFE!
  Delete "$INSTDIR\app.py"
  Delete "$INSTDIR\run.bat"
  Delete "$INSTDIR\run.sh"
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
  RMDir /r "$INSTDIR\electron"
  RMDir /r "$INSTDIR\sample_data"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\LifeLedger.lnk"
  RMDir /r "$SMPROGRAMS\LifeLedger"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger"
  DeleteRegKey HKCU "Software\LifeLedger"
SectionEnd
