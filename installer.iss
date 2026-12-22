; My-Clicky installer (Slice D) - per-user, no admin required.
; Build:  "C:\Users\youssef\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer.iss
; Output: Output\MyClicky-Setup.exe

[Setup]
AppName=My-Clicky
AppVersion=1.0.0
AppPublisher=Youssef Gharbi
DefaultDirName={localappdata}\MyClicky
DefaultGroupName=My-Clicky
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=MyClicky-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\MyClicky.exe

[Files]
Source: "dist\MyClicky\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Tasks]
Name: "autostart"; Description: "Start My-Clicky at sign-in (you can remove it later from Windows Startup apps)"; Flags: unchecked

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "MyClicky"; ValueData: """{app}\MyClicky.exe"""; Flags: uninsdeletevalue; Tasks: autostart

[Icons]
Name: "{group}\My-Clicky"; Filename: "{app}\MyClicky.exe"
Name: "{group}\Uninstall My-Clicky"; Filename: "{uninstallexe}"
Name: "{userdesktop}\My-Clicky"; Filename: "{app}\MyClicky.exe"

[Run]
Filename: "{app}\MyClicky.exe"; Description: "Launch My-Clicky now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
