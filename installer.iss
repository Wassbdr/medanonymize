; Installeur Windows MedAnonymize (Inno Setup).
;
; Produit `MedAnonymize-Setup.exe` à partir du dossier `dist/MedAnonymize` généré par
; PyInstaller en mode onedir. La compression LZMA ramène un bundle de ~1,8 Go sous la
; limite de 2 Go par fichier des GitHub Releases.

#define AppName "MedAnonymize"
#define AppVersion GetEnv('MEDANONYMIZE_VERSION')
#if AppVersion == ""
  #define AppVersion "2.0.0"
#endif

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=MedAnonymize
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
OutputDir=installer
OutputBaseFilename=MedAnonymize-Setup
Compression=lzma2/max
SolidCompression=yes
; L'installation par utilisateur évite d'exiger des droits administrateur.
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
LicenseFile=LICENSE-THIRD-PARTY.txt
WizardStyle=modern

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "dist\MedAnonymize\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\MedAnonymize.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\MedAnonymize.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"

[Run]
Filename: "{app}\MedAnonymize.exe"; Description: "Lancer MedAnonymize"; Flags: nowait postinstall skipifsilent

[Registry]
; Ouvre l'interface locale au démarrage de l'application.
Root: HKCU; Subkey: "Software\{#AppName}"; ValueType: string; ValueName: "OpenBrowser"; ValueData: "1"; Flags: uninsdeletekey
