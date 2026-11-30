; RigLab installer (Inno Setup 6/7). Built by installer\build.py - values below come from it.
#ifndef AppVer
  #define AppVer "0.0.0"
#endif
#ifndef DistDir
  #error DistDir not set - run installer/build.py
#endif
; the official PawnIO installer (pinned in riglab/core/bundled.py; build.py passes these in)
#ifndef PawnUrl
  #define PawnUrl "https://github.com/namazso/PawnIO.Setup/releases/latest/download/PawnIO_setup.exe"
#endif
#ifndef PawnSha
  #define PawnSha ""
#endif
#define FwRule "RigLab lighting service (this PC only)"

[Setup]
AppId={{6B1F4E2A-8C3D-4F7A-9E51-2D7C0B9A4E31}
AppName=RigLab
AppVersion={#AppVer}
AppVerName=RigLab {#AppVer}
AppPublisher=RigLab
AppPublisherURL=https://github.com/edenmichaels/riglab
AppSupportURL=https://github.com/edenmichaels/riglab/issues
AppUpdatesURL=https://github.com/edenmichaels/riglab/releases/latest
AppCopyright=Copyright (c) RigLab
DefaultDirName={autopf}\RigLab
DefaultGroupName=RigLab
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=RigLab-Setup-{#AppVer}
SetupIconFile={#SrcDir}\riglab\web\riglab.ico
UninstallDisplayIcon={app}\RigLab.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#AppVer}
VersionInfoProductVersion={#AppVer}
VersionInfoCompany=RigLab
VersionInfoProductName=RigLab
VersionInfoDescription=RigLab installer
UninstallDisplayName=RigLab {#AppVer}
; admin is needed: RigLab installs to Program Files and reads hardware sensors / controls fans (which Windows
; only allows for administrators). The installer asks once; RigLab then starts without prompts (scheduled task).
#ifdef Sign
SignTool=riglab
SignedUninstaller=yes
#endif

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "sensordriver"; Description: "Install the sensor driver (PawnIO). Needed for CPU and motherboard temperatures and fan control. Some anti-cheat systems (e.g. FACEIT) may flag it. You can add or remove it later in RigLab's Settings."; GroupDescription: "Sensor driver:"; Check: not PawnIOInstalled
Name: "autostart"; Description: "Start RigLab with Windows (in the tray, so fan curves, lighting and alerts keep working)"; GroupDescription: "Startup:"; Flags: unchecked

[InstallDelete]
; upgrades: clear the old program files first so nothing stale is left behind (settings live in %APPDATA%\RigLab)
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\RigLab"; Filename: "{app}\RigLab.exe"
Name: "{autodesktop}\RigLab"; Filename: "{app}\RigLab.exe"; Tasks: desktopicon

[Run]
; RigLab needs administrator rights, so "start with Windows" is a scheduled task (a normal Run key can't elevate)
Filename: "schtasks.exe"; Parameters: "/Create /F /TN ""RigLab"" /SC ONLOGON /RL HIGHEST /TR ""\""{app}\RigLab.exe\"" --minimized"""; Flags: runhidden; Tasks: autostart
Filename: "schtasks.exe"; Parameters: "/Delete /F /TN ""RigLab"""; Flags: runhidden; Tasks: not autostart
; RigLab's lighting service only talks to RigLab on this PC (127.0.0.1). Blocking every other computer also means
; Windows never pops up "allow network access?" for it. (Windows doesn't apply firewall rules to 127.0.0.1.)
Filename: "netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#FwRule}"""; Flags: runhidden
Filename: "netsh.exe"; Parameters: "advfirewall firewall add rule name=""{#FwRule}"" dir=in action=block program=""{app}\vendor\openrgb\OpenRGB.exe"" enable=yes profile=any"; Flags: runhidden
Filename: "{app}\RigLab.exe"; Description: "Start RigLab now"; Flags: nowait postinstall skipifsilent shellexec runascurrentuser

[UninstallRun]
Filename: "taskkill.exe"; Parameters: "/F /IM RigLab.exe"; Flags: runhidden; RunOnceId: "KillRigLab"
Filename: "taskkill.exe"; Parameters: "/F /IM PresentMon.exe"; Flags: runhidden; RunOnceId: "KillPresentMon"
Filename: "schtasks.exe"; Parameters: "/Delete /F /TN ""RigLab"""; Flags: runhidden; RunOnceId: "DelTask"
Filename: "schtasks.exe"; Parameters: "/Delete /F /TN ""RigLab\Start RigLab"""; Flags: runhidden; RunOnceId: "DelTask2"
Filename: "schtasks.exe"; Parameters: "/Delete /F /TN ""RigLab\Weekly health check"""; Flags: runhidden; RunOnceId: "DelTask3"
Filename: "netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#FwRule}"""; Flags: runhidden; RunOnceId: "DelFw"

[UninstallDelete]
; everything RigLab put in its program folder (tools, logs, caches) - nothing is left behind
Type: filesandordirs; Name: "{app}"

[Code]
procedure KillRunning();
var Code: Integer;
begin
  // ask RigLab to close (it hands fans and lights back), then force-close as a fallback so no file is locked
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM RigLab.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(2500);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM RigLab.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM PresentMon.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  // the private OpenRGB copy in the RigLab vendor folder must not hold its files open during an upgrade
  Exec('powershell.exe', '-NoProfile -Command "Get-Process OpenRGB -ErrorAction SilentlyContinue | Where-Object { $_.Path -like ''*\RigLab\vendor\*'' } | Stop-Process -Force"',
       '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

// ---- sensor driver (PawnIO): detected, never reinstalled or downgraded; installed with its own signed installer
var PawnRestart: Boolean;

function PawnIOInstalled(): Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\PawnIO');
end;

function PawnSetup(): String;
begin
  Result := ExpandConstant('{app}\vendor\pawnio\PawnIO_setup.exe');
end;

function SignatureValid(F: String): Boolean;
var Code: Integer;
begin
  Result := Exec('powershell.exe', '-NoProfile -Command "if ((Get-AuthenticodeSignature -LiteralPath ''' + F +
                 ''').Status -eq ''Valid'') { exit 0 } else { exit 1 }"', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

procedure InstallPawnIO();
var Code: Integer; Setup, Later: String;
begin
  Later := #13#10 + #13#10 + 'RigLab still works. You can add the sensor driver later in Settings > RigLab setup.';
  if PawnIOInstalled() then exit;
  Setup := PawnSetup();
  if not FileExists(Setup) then
  begin
    // not bundled (yet): fetch the official installer from its author's GitHub releases right now
    WizardForm.StatusLabel.Caption := 'Downloading the sensor driver (PawnIO)...';
    try
      DownloadTemporaryFile('{#PawnUrl}', 'PawnIO_setup.exe', '{#PawnSha}', nil);
    except
      SuppressibleMsgBox('The sensor driver couldn''t be downloaded (is the internet connected?).' + Later, mbInformation, MB_OK, IDOK);
      exit;
    end;
    ForceDirectories(ExtractFileDir(Setup));
    Exec(ExpandConstant('{cmd}'), '/c copy /y "' + ExpandConstant('{tmp}\PawnIO_setup.exe') + '" "' + Setup + '"', '', SW_HIDE, ewWaitUntilTerminated, Code);
  end;
  WizardForm.StatusLabel.Caption := 'Checking the sensor driver''s digital signature...';
  if not SignatureValid(Setup) then
  begin
    DeleteFile(Setup);
    SuppressibleMsgBox('The sensor driver''s digital signature couldn''t be confirmed, so it wasn''t installed.' + Later, mbError, MB_OK, IDOK);
    exit;
  end;
  WizardForm.StatusLabel.Caption := 'Installing the sensor driver (PawnIO) - this takes a few seconds...';
  WizardForm.ProgressGauge.Style := npbstMarquee;
  if Exec(Setup, '-install -silent', '', SW_HIDE, ewWaitUntilTerminated, Code) and ((Code = 0) or (Code = 3010)) then
  begin
    RegWriteStringValue(HKLM, 'Software\RigLab', 'PawnIOByRigLab', '1');
    if Code = 3010 then PawnRestart := True;
  end
  else
    SuppressibleMsgBox('The sensor driver didn''t install (code ' + IntToStr(Code) + ').' + Later, mbError, MB_OK, IDOK);
  WizardForm.ProgressGauge.Style := npbstNormal;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('sensordriver') then
    InstallPawnIO();
end;

function NeedRestart(): Boolean;
begin
  Result := PawnRestart;    // Windows asked for a restart to finish installing the driver
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  KillRunning();
  Result := '';
end;

// ---- uninstall: ask whether to keep settings (fan curves, lighting, licence, history). Silent uninstall keeps them.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Data, By: String; Code: Integer;
begin
  // the sensor driver: only offered for removal if RigLab installed it. Default is KEEP (other apps may use it).
  if (CurUninstallStep = usUninstall) and PawnIOInstalled() and not UninstallSilent() and
     RegQueryStringValue(HKLM, 'Software\RigLab', 'PawnIOByRigLab', By) and (By = '1') and FileExists(PawnSetup()) then
  begin
    if MsgBox('Also remove the sensor driver (PawnIO)?' + #13#10 + #13#10 +
              'Keep it if you use other hardware apps (for example FanControl, LibreHardwareMonitor or OpenRGB) - they may need it.' + #13#10 +
              'Choose Yes to remove it as well.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      if Exec(PawnSetup(), '-uninstall -silent', '', SW_HIDE, ewWaitUntilTerminated, Code) and ((Code = 0) or (Code = 3010)) then
        RegDeleteValue(HKLM, 'Software\RigLab', 'PawnIOByRigLab')
      else
        MsgBox('The sensor driver couldn''t be removed (code ' + IntToStr(Code) + '). You can remove "PawnIO" in Settings > Apps.', mbError, MB_OK);
    end;
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    Data := ExpandConstant('{userappdata}\RigLab');
    if DirExists(Data) and not UninstallSilent() then
      if MsgBox('Do you want to keep your RigLab settings?' + #13#10 + #13#10 +
                'Keep them if you might install RigLab again (your fan curves, lighting, licence and history stay).' + #13#10 +
                'Choose No to remove everything RigLab saved on this PC.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON1) = IDNO then
        DelTree(Data, True, True, True);
  end;
end;
