[Setup]
AppId=VozLocalDesktop
AppName=VozLocal
AppVersion=1.0.0
DefaultDirName={localappdata}\Programs\VozLocal
DefaultGroupName=VozLocal
DisableProgramGroupPage=yes
OutputDir=instalador
OutputBaseFilename=VozLocal-Setup-x64
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
WizardStyle=modern
UninstallDisplayIcon={app}\VozLocal.exe

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "dist\VozLocal\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\VozLocal"; Filename: "{app}\VozLocal.exe"
Name: "{autodesktop}\VozLocal"; Filename: "{app}\VozLocal.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\VozLocal.exe"; Description: "Abrir VozLocal"; Flags: nowait postinstall skipifsilent
