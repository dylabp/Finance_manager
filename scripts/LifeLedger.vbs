' Silent windowless launcher for LifeLedger on Windows (no CMD terminal stays open).
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))  ' scripts\ lives one level below the app root
sh.CurrentDirectory = root

realExe = root & "\electron-runtime\LifeLedger.exe"
If fso.FileExists(realExe) Then
    sh.Run """" & realExe & """", 0, False
    WScript.Quit 0
End If

electronExe = root & "\electron-runtime\electron.exe"
If fso.FileExists(electronExe) Then
    sh.Run """" & electronExe & """ """ & root & "\electron""", 0, False
    WScript.Quit 0
End If

' Try pythonw / pyw first (zero console window)
On Error Resume Next
sh.Run "pyw -3 """ & root & "\app.py""", 0, False
If Err.Number = 0 Then WScript.Quit 0
Err.Clear

sh.Run "pythonw """ & root & "\app.py""", 0, False
If Err.Number = 0 Then WScript.Quit 0
Err.Clear

' Final fallback: python launched hidden (window style 0)
sh.Run "python """ & root & "\app.py""", 0, False
