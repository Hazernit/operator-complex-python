; Build only from the verified pair supplied by scripts/build_native_installer.py.
[Setup]
AppId=OperatorComplex.Desktop
AppName=Operator Complex
AppVersion={#DesktopVersion}
AppVerName=Operator Complex {#ReleaseTag}
AppPublisher=Operator Complex
VersionInfoVersion={#DesktopVersion}.0
VersionInfoDescription=Operator Complex Desktop Setup
DefaultDirName={localappdata}\Programs\Operator Complex
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.19041
DisableDirPage=no
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\launcher\OperatorComplex.Launcher.exe
OutputDir={#OutputFolder}
OutputBaseFilename={#OutputName}
Compression=lzma2/fast
SolidCompression=yes
SetupLogging=yes
WizardStyle=modern
AllowUNCPath=no
AllowNetworkDrive=no
CloseApplications=no
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
english.BundleError=Could not start %1 or verify its resources. Check the installation log and reinstall the full package.
russian.BundleError=Не удалось запустить %1 или проверить ресурсы. Проверьте журнал установки и повторите установку полного комплекта.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#DesktopFolder}\*"; DestDir: "{app}\OperatorComplexNewInterface"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#LauncherFolder}\*"; Excludes: "\launcher.manifest.json"; DestDir: "{app}\launcher"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#LauncherFolder}\launcher.manifest.json"; DestDir: "{app}\launcher"; Flags: ignoreversion; AfterInstall: VerifyInstalledBundle

[Icons]
Name: "{userprograms}\Operator Complex"; Filename: "{app}\launcher\OperatorComplex.Launcher.exe"; WorkingDir: "{app}\launcher"
Name: "{userdesktop}\Operator Complex"; Filename: "{app}\launcher\OperatorComplex.Launcher.exe"; WorkingDir: "{app}\launcher"; Tasks: desktopicon

[Run]
Filename: "{app}\launcher\OperatorComplex.Launcher.exe"; WorkingDir: "{app}\launcher"; Description: "{cm:LaunchProgram,Operator Complex}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CheckComponent(const Name, FileName: String);
var
  ExitCode: Integer;
begin
  if not Exec(FileName, '--verify-bundle', ExtractFileDir(FileName), SW_HIDE, ewWaitUntilTerminated, ExitCode)
    or (ExitCode <> 0) then
    RaiseException(FmtMessage(CustomMessage('BundleError'), [Name]));
end;

procedure VerifyInstalledBundle;
begin
  CheckComponent('Desktop', ExpandConstant('{app}\OperatorComplexNewInterface\OperatorComplexNewInterface.exe'));
  CheckComponent('Launcher', ExpandConstant('{app}\launcher\OperatorComplex.Launcher.exe'));
end;
