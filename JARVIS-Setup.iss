[Setup]
AppName=J.A.R.V.I.S.
AppVersion=8.0.0
AppPublisher=JARVIS Project
DefaultDirName={localappdata}\Programs\JARVIS
DefaultGroupName=JARVIS
OutputDir=installer-output
OutputBaseFilename=JARVIS-8.0-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\JARVIS.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Files]
Source: "dist\JARVIS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\JARVIS"; Filename: "{app}\JARVIS.exe"; Parameters: "--mic-on --show-replies"; WorkingDir: "{app}"
Name: "{userdesktop}\JARVIS"; Filename: "{app}\JARVIS.exe"; Parameters: "--mic-on --show-replies"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\JARVIS.exe"; Parameters: "--show-replies"; Description: "Launch JARVIS"; Flags: nowait postinstall skipifsilent