; Inno Setup script for StarForge. Built by .github/workflows/build.yml:
;   ISCC /DMyAppVersion=0.1.0 installer\starforge.iss
; Installs per user (no admin prompt) to %LOCALAPPDATA%\Programs\StarForge.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{3B7F0C1E-52A9-4E0D-8C63-A1D94E6F2B75}
AppName=StarForge
AppVersion={#MyAppVersion}
AppVerName=StarForge {#MyAppVersion}
AppPublisher=Bex (LibexiL)
AppPublisherURL=https://github.com/LibexiL/StarForge
AppSupportURL=https://github.com/LibexiL/StarForge/issues
AppUpdatesURL=https://github.com/LibexiL/StarForge/releases
UninstallDisplayName=StarForge
UninstallDisplayIcon={app}\StarForge.exe
DefaultDirName={autopf}\StarForge
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist
OutputBaseFilename=StarForge-Setup-v{#MyAppVersion}
SetupIconFile=..\assets\starforge.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\StarForge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\StarForge"; Filename: "{app}\StarForge.exe"
Name: "{autodesktop}\StarForge"; Filename: "{app}\StarForge.exe"; Tasks: desktopicon

[Registry]
; StarForge adds its own "start with Windows" entry; uninstalling removes it.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "StarForge"; ValueType: none; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\StarForge.exe"; Description: "{cm:LaunchProgram,StarForge}"; Flags: nowait postinstall skipifsilent
; After a silent self-update, start StarForge again the way it was: /RELAUNCH=window or /RELAUNCH=tray
Filename: "{app}\StarForge.exe"; Parameters: "--updated"; Flags: nowait; Check: Relaunch('window')
Filename: "{app}\StarForge.exe"; Parameters: "--updated --tray"; Flags: nowait; Check: Relaunch('tray')

[Code]
function Relaunch(How: String): Boolean;
begin
  Result := CompareText(ExpandConstant('{param:RELAUNCH|no}'), How) = 0;
end;
