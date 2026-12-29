; NSIS Installer Script for LifeLedger (Windows 10 / 11)
; Builds: dist\LifeLedger-Setup.exe
;
; * Per-user install (no admin needed). Your data\ folder is never touched (install, repair or uninstall).
; * Run it again on a machine that already has LifeLedger and it offers Repair / Uninstall.
;   Silent repair:  LifeLedger-Setup.exe /S /REPAIR
; * With HAS_ELECTRON_RUNTIME the bundled electron-runtime\LifeLedger.exe is a real "LifeLedger" program
;   (see backend\desktop_shell.py), so the taskbar pins and reopens LifeLedger, never Electron or Chrome.

Unicode True
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!insertmacro GetParameters
!insertmacro GetOptions

!ifndef APP_VERSION
  !define APP_VERSION "12.20.11"
!endif

!define MUI_ICON "..\electron\icon.ico"
!define MUI_UNICON "..\electron\icon.ico"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\LifeLedger"

Name "LifeLedger ${APP_VERSION}"
OutFile "..\dist\LifeLedger-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\LifeLedger"
InstallDirRegKey HKCU "Software\LifeLedger" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!define MUI_ABORTWARNING

Var Repair

; ---------------------------------------------------------------- pages
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipIfRepair
!insertmacro MUI_PAGE_WELCOME
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipIfRepair
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchLifeLedger
!define MUI_FINISHPAGE_RUN_TEXT "Launch LifeLedger now"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Function SkipIfRepair
  ${If} $Repair == 1
    Abort
  ${EndIf}
FunctionEnd

Function LaunchLifeLedger
  !ifdef HAS_ELECTRON_RUNTIME
    Exec '"$INSTDIR\electron-runtime\LifeLedger.exe"'
  !else
    Exec '"$INSTDIR\run.bat"'
  !endif
FunctionEnd

; Already installed? Offer Repair / Uninstall instead of a blind reinstall.
Function .onInit
  StrCpy $Repair 0
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/REPAIR" $1
  ${IfNot} ${Errors}
    StrCpy $Repair 1
  ${EndIf}
  ClearErrors

  ReadRegStr $2 HKCU "Software\LifeLedger" "InstallDir"
  ${If} $2 != ""
  ${AndIf} ${FileExists} "$2\app.py"
    StrCpy $INSTDIR $2
    ${If} $Repair == 0
      IfSilent silent_existing ask_existing
      silent_existing:
        StrCpy $Repair 1
        Goto init_done
      ask_existing:
        MessageBox MB_YESNOCANCEL|MB_ICONQUESTION "LifeLedger is already installed in:$\r$\n$2$\r$\n$\r$\nYes  =  Repair it (reinstall the program files and fix the shortcuts)$\r$\nNo  =  Uninstall it$\r$\nCancel  =  Do nothing$\r$\n$\r$\nYour data is never touched." IDYES choose_repair IDNO choose_uninstall
        Quit
      choose_repair:
        StrCpy $Repair 1
        Goto init_done
      choose_uninstall:
        Exec '"$2\Uninstall.exe"'
        Quit
    ${EndIf}
  ${Else}
    ; Nothing installed: /REPAIR makes no sense, install normally.
    StrCpy $Repair 0
  ${EndIf}
  init_done:
FunctionEnd

; ---------------------------------------------------------------- install
Section "LifeLedger" SecMain
  SectionIn RO

  ; Close a running LifeLedger so its files can be replaced (gentle first, then forced). Data is safe either way.
  nsExec::ExecToLog 'taskkill /IM LifeLedger.exe'
  Sleep 1500
  nsExec::ExecToLog 'taskkill /F /IM LifeLedger.exe'

  SetOutPath "$INSTDIR"

  ; Copy app files (data\ is never packaged or overwritten)
  File "..\app.py"
  File "..\run.bat"
  File "..\run.sh"
  File "..\requirements.txt"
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

  SetOutPath "$INSTDIR\scripts"
  File /r "..\scripts\*.*"

  SetOutPath "$INSTDIR\widgets"
  File /r "..\widgets\*.*"

  SetOutPath "$INSTDIR\sample_data"
  File /r /x "__pycache__" /x "*.pyc" "..\sample_data\*.*"

  SetOutPath "$INSTDIR\sample_packs"
  File /r "..\sample_packs\*.*"

  !ifdef HAS_ELECTRON_RUNTIME
    SetOutPath "$INSTDIR\electron-runtime"
    File /r "..\electron-runtime\*.*"
    ; Older installs had a plain electron.exe here; the pinned program is LifeLedger.exe now.
    Delete "$INSTDIR\electron-runtime\electron.exe"
  !endif

  ; Clean up files that older versions kept in the install root (now in scripts\)
  Delete "$INSTDIR\install-app.bat"
  Delete "$INSTDIR\install-app.sh"
  Delete "$INSTDIR\install-shortcut.sh"
  Delete "$INSTDIR\install-kde-widget.sh"
  Delete "$INSTDIR\install-rainmeter-widget.bat"
  Delete "$INSTDIR\setup-garmin.bat"
  Delete "$INSTDIR\setup-garmin.sh"
  Delete "$INSTDIR\Create Shortcut (Windows).bat"
  Delete "$INSTDIR\Create Shortcut (Linux KDE Plasma).sh"
  Delete "$INSTDIR\lifeledger.desktop"
  Delete "$INSTDIR\LifeLedger.vbs"
  RMDir /r "$INSTDIR\kde-plasma-widget"
  RMDir /r "$INSTDIR\kde-plasma-widget-bills"
  RMDir /r "$INSTDIR\kde-plasma-widget-strip"
  RMDir /r "$INSTDIR\kde-plasma-widget-tasks"
  RMDir /r "$INSTDIR\rainmeter-widget"

  ; Hidden VBS launcher fallback (no flashing console window when the runtime isn't bundled)
  FileOpen $1 "$INSTDIR\Launch LifeLedger.vbs" w
  FileWrite $1 'Set WshShell = CreateObject("WScript.Shell")$\r$\n'
  FileWrite $1 'WshShell.CurrentDirectory = "$INSTDIR"$\r$\n'
  FileWrite $1 'WshShell.Run Chr(34) & "$INSTDIR\run.bat" & Chr(34), 0, False$\r$\n'
  FileClose $1

  ; Uninstaller + Add/Remove Programs entry
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\LifeLedger" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "LifeLedger"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\electron\icon.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "LifeLedger Personal Project"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1

  ; Start Menu & Desktop shortcuts. The runtime build then rewrites them from LifeLedger.exe itself so they carry
  ; the window's AppUserModelID (this is what makes taskbar pinning stick as LifeLedger).
  CreateDirectory "$SMPROGRAMS\LifeLedger"
  SetOutPath "$INSTDIR"
  !ifdef HAS_ELECTRON_RUNTIME
    CreateShortCut "$SMPROGRAMS\LifeLedger\LifeLedger.lnk" "$INSTDIR\electron-runtime\LifeLedger.exe" "" "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
    CreateShortCut "$DESKTOP\LifeLedger.lnk" "$INSTDIR\electron-runtime\LifeLedger.exe" "" "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
    CreateShortCut "$SMPROGRAMS\LifeLedger\Repair LifeLedger shortcuts.lnk" "$INSTDIR\electron-runtime\LifeLedger.exe" "--repair-shortcuts" "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "Fix the Desktop, Start Menu and taskbar shortcuts"
    ; Not ExecWait: never let a slow window start block the installer. It rewrites the shortcuts and exits by itself.
    Exec '"$INSTDIR\electron-runtime\LifeLedger.exe" --repair-shortcuts'
    Sleep 3000
  !else
    CreateShortCut "$SMPROGRAMS\LifeLedger\LifeLedger.lnk" "wscript.exe" '"$INSTDIR\Launch LifeLedger.vbs"' "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
    CreateShortCut "$DESKTOP\LifeLedger.lnk" "wscript.exe" '"$INSTDIR\Launch LifeLedger.vbs"' "$INSTDIR\electron\icon.ico" 0 SW_SHOWNORMAL "" "LifeLedger Personal Life Hub"
  !endif
  CreateShortCut "$SMPROGRAMS\LifeLedger\Uninstall LifeLedger.lnk" "$INSTDIR\Uninstall.exe" "" "$INSTDIR\electron\icon.ico" 0

  ; Offer Python 3 + Git CLI via winget if missing (skipped on silent installs and repairs)
  ${IfNot} ${Silent}
  ${AndIf} $Repair == 0
    nsExec::ExecToStack 'cmd /c where py >nul 2>&1 || where python >nul 2>&1'
    Pop $0
    ${If} $0 != 0
      MessageBox MB_ICONQUESTION|MB_YESNO "Python 3 was not detected in PATH.$\r$\n$\r$\nRun the setup helper now to install Python 3.12 and Git CLI via winget?$\r$\n(You can also do this later in LifeLedger: Settings, System, Desktop setup.)" IDYES do_auto_deps IDNO skip_auto_deps
      do_auto_deps:
        ExecWait 'cmd /c "$INSTDIR\scripts\install-app.bat"'
      skip_auto_deps:
    ${EndIf}
  ${EndIf}
SectionEnd

; ---------------------------------------------------------------- uninstall
Section "Uninstall"
  ; Remove program files ONLY. $INSTDIR\data\ stays safe.
  nsExec::ExecToLog 'taskkill /F /IM LifeLedger.exe'

  Delete "$INSTDIR\app.py"
  Delete "$INSTDIR\run.bat"
  Delete "$INSTDIR\run.sh"
  Delete "$INSTDIR\requirements.txt"
  Delete "$INSTDIR\Launch LifeLedger.vbs"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\package_clean.py"
  Delete "$INSTDIR\Uninstall.exe"
  ; leftovers from older versions that kept these in the root
  Delete "$INSTDIR\install-app.bat"
  Delete "$INSTDIR\install-app.sh"
  Delete "$INSTDIR\install-shortcut.sh"
  Delete "$INSTDIR\setup-garmin.bat"
  Delete "$INSTDIR\setup-garmin.sh"
  Delete "$INSTDIR\Create Shortcut (Windows).bat"
  Delete "$INSTDIR\Create Shortcut (Linux KDE Plasma).sh"
  Delete "$INSTDIR\lifeledger.desktop"
  Delete "$INSTDIR\LifeLedger.vbs"
  RMDir /r "$INSTDIR\backend"
  RMDir /r "$INSTDIR\static"
  RMDir /r "$INSTDIR\mobile"
  RMDir /r "$INSTDIR\electron"
  RMDir /r "$INSTDIR\electron-runtime"
  RMDir /r "$INSTDIR\scripts"
  RMDir /r "$INSTDIR\widgets"
  RMDir /r "$INSTDIR\sample_data"
  RMDir /r "$INSTDIR\sample_packs"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\LifeLedger.lnk"
  RMDir /r "$SMPROGRAMS\LifeLedger"
  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "Software\LifeLedger"
SectionEnd
