; JustLED - Inno Setup 6 kurulum betiği
;
; Tek bir JustLED-Setup-<sürüm>.exe; uygulamayı, paketlenmiş OpenRGB'yi ve (isteğe bağlı)
; PawnIO sürücüsünü kurar. Son kullanıcının OpenRGB'yi ayrıca indirmesi gerekmez.
;
; Derleme (depo kökünden; önce PyInstaller çıktısı dist\JustLED\ hazır olmalı):
;   ISCC.exe /DAppVersion=0.1.0 packaging\installer.iss
; scripts\build.ps1 bunu otomatik yapar. Çıktı: dist\JustLED-Setup-<sürüm>.exe
;
; Kodlama: Bu dosya Türkçe karakterler içerdiği için UTF-8 *BOM'lu* kaydedilmelidir
; (Inno Setup 6, BOM'suz dosyaları ANSI kabul eder).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "JustLED"
#define AppExe "JustLED.exe"
#define AppPublisher "JustLED"

[Setup]
AppId={{5B8B13A8-4CA0-49F4-85B7-7C7E5AC5DF56}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} Kurulumu
; PawnIO sürücüsü yönetici yetkisi istediği için makine geneli kurulum.
PrivilegesRequired=admin
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
SetupIconFile=justled.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
OutputDir=..\dist
OutputBaseFilename=JustLED-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
; "Windows ile başlat" görevi HKCU'ya yazar; yönetici kurulumundaki uyarıyı bilerek kapatıyoruz.
UsedUserAreasWarning=no
ShowLanguageDialog=auto

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
turkish.TaskPawnIO=RAM/anakart RGB desteği (PawnIO sürücüsü)
english.TaskPawnIO=RAM/motherboard RGB support (PawnIO driver)
turkish.TaskService=OpenRGB'yi arka plan hizmeti olarak çalıştır (yönetici gerektirmeden tüm cihazlar)
english.TaskService=Run OpenRGB as a background service (all devices without admin rights)
turkish.StatusService=OpenRGB hizmeti kaydediliyor...
english.StatusService=Registering OpenRGB service...
turkish.TaskAutostart=Windows ile başlat
english.TaskAutostart=Start with Windows
turkish.GroupDrivers=Donanım desteği:
english.GroupDrivers=Hardware support:
turkish.GroupOther=Diğer:
english.GroupOther=Other:
turkish.StatusPawnIO=PawnIO sürücüsü kuruluyor...
english.StatusPawnIO=Installing PawnIO driver...
turkish.PawnIOFailed=PawnIO sürücüsü kurulamadı (çıkış kodu: %1). JustLED çalışır, ancak RAM/anakart RGB cihazları algılanmayabilir. PawnIO'yu daha sonra https://pawnio.eu adresinden kurabilirsiniz.
english.PawnIOFailed=PawnIO driver installation failed (exit code: %1). JustLED will work, but RAM/motherboard RGB devices may not be detected. You can install PawnIO later from https://pawnio.eu.
turkish.UninstallNote=Not: PawnIO sürücüsü başka programlar tarafından da kullanılabileceği için kaldırılmadı. İsterseniz "Uygulamalar" bölümünden ayrıca kaldırabilirsiniz.
english.UninstallNote=Note: The PawnIO driver was not removed because other programs may use it. You can uninstall it separately from "Apps".

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "pawnio"; Description: "{cm:TaskPawnIO}"; GroupDescription: "{cm:GroupDrivers}"
; OpenRGB 1.1 hizmet modu: özel bir bayrak yok; OpenRGB.exe Hizmet Denetim Yöneticisi (SCM)
; tarafından başlatıldığını algılar (hizmet adı "OpenRGB") ve 6742 portunda başsız SDK sunucusu
; çalıştırır. Böylece JustLED yönetici olmadan RAM/anakart RGB'ye erişir; JustLED port açık
; olduğunu görünce kendi OpenRGB'sini başlatmaz. Hizmet ayarlarını {app}\openrgb\service_config
; içine yazar.
Name: "service"; Description: "{cm:TaskService}"; GroupDescription: "{cm:GroupDrivers}"
Name: "autostart"; Description: "{cm:TaskAutostart}"; GroupDescription: "{cm:GroupOther}"; Flags: unchecked

[Files]
; PyInstaller onedir çıktısı (JustLED.exe, _internal\, openrgb\, THIRD_PARTY_NOTICES.md)
Source: "..\dist\JustLED\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; PawnIO kurulumu yalnızca geçici klasöre çıkarılır ve [Code] içinde çalıştırılır.
Source: "..\vendor\pawnio\PawnIO_setup.exe"; Flags: dontcopy

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Kaldırmadan önce bu klasörden çalışan JustLED ve paketlenmiş OpenRGB süreçlerini kapat
; (kullanıcının ayrıca kurduğu başka bir OpenRGB'ye dokunulmaz).
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Get-Process JustLED,OpenRGB -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{app}\*' } | Stop-Process -Force"""; Flags: runhidden waituntilterminated; RunOnceId: "StopJustLED"

[UninstallDelete]
; OpenRGB çalışırken kendi klasörüne yazdığı dosyalar (hizmet modunda service_config\ vb.)
Type: filesandordirs; Name: "{app}\openrgb"
Type: dirifempty; Name: "{app}"

[Code]
var
  PawnIONeedsRestart: Boolean;

procedure StopRunningCopies();
var
  ResultCode: Integer;
begin
  // Güncelleme sırasında eski sürümün kilitli dosyalarını serbest bırak.
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -ExecutionPolicy Bypass -Command "Get-Process JustLED,OpenRGB -ErrorAction SilentlyContinue | Where-Object { $_.Path -like ''' +
    ExpandConstant('{app}') + '\*'' } | Stop-Process -Force"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

const
  ServiceName = 'OpenRGB';
  ServiceKey = 'SYSTEM\CurrentControlSet\Services\OpenRGB';

function RunSc(const Params: String): Integer;
var
  ResultCode: Integer;
begin
  if Exec(ExpandConstant('{sys}\sc.exe'), Params, '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Result := ResultCode
  else
    Result := -1;
end;

// Yalnızca BİZİM kaydettiğimiz (ImagePath'i {app} içinde olan) OpenRGB hizmetine dokun;
// kullanıcının resmi OpenRGB kurulumuyla gelen aynı adlı hizmet etkilenmesin.
function IsOurService(): Boolean;
var
  ImagePath: String;
begin
  Result := False;
  if RegQueryStringValue(HKLM, ServiceKey, 'ImagePath', ImagePath) then
    Result := Pos(Lowercase(ExpandConstant('{app}\openrgb\')), Lowercase(ImagePath)) > 0;
end;

function ServiceExists(): Boolean;
begin
  Result := RegKeyExists(HKLM, ServiceKey);
end;

procedure StopOurService();
begin
  if IsOurService() then
  begin
    RunSc('stop ' + ServiceName);
    Sleep(2000);
  end;
end;

procedure RemoveOurService();
begin
  if IsOurService() then
  begin
    RunSc('stop ' + ServiceName);
    Sleep(2000);
    RunSc('delete ' + ServiceName);
  end;
end;

procedure RegisterService();
var
  ExePath: String;
begin
  WizardForm.StatusLabel.Caption := CustomMessage('StatusService');
  ExePath := ExpandConstant('{app}\openrgb\OpenRGB.exe');
  if ServiceExists() and not IsOurService() then
    Exit; // Başka bir OpenRGB hizmeti zaten var; 6742 portunu o sağlar.
  if not ServiceExists() then
    RunSc('create ' + ServiceName + ' binPath= "\"' + ExePath + '\"" start= auto DisplayName= "OpenRGB (JustLED)"');
  RunSc('description ' + ServiceName + ' "JustLED için OpenRGB SDK sunucusu (port 6742)"');
  RunSc('failure ' + ServiceName + ' reset= 86400 actions= restart/5000/restart/5000/restart/5000');
  RunSc('start ' + ServiceName);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  // Güncellemede: hizmeti ve çalışan kopyaları durdur ki dosyalar üzerine yazılabilsin.
  StopOurService();
  StopRunningCopies();
  Result := '';
end;

procedure InstallPawnIO();
var
  ResultCode: Integer;
begin
  WizardForm.StatusLabel.Caption := CustomMessage('StatusPawnIO');
  ExtractTemporaryFile('PawnIO_setup.exe');
  // PawnIO.Setup sessiz kurulum bayrakları: "-install -silent" (kaldırma: "-uninstall -silent").
  // Başarı kodları: 0, 3010 (yeniden başlatma gerekli).
  if Exec(ExpandConstant('{tmp}\PawnIO_setup.exe'), '-install -silent', '',
          SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    if ResultCode = 3010 then
      PawnIONeedsRestart := True
    else if ResultCode <> 0 then
      SuppressibleMsgBox(FmtMessage(CustomMessage('PawnIOFailed'), [IntToStr(ResultCode)]),
        mbInformation, MB_OK, IDOK);
  end
  else
    SuppressibleMsgBox(FmtMessage(CustomMessage('PawnIOFailed'), [SysErrorMessage(ResultCode)]),
      mbInformation, MB_OK, IDOK);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    // Önce PawnIO (hizmet SMBus erişimi için ona ihtiyaç duyar), sonra hizmet.
    if WizardIsTaskSelected('pawnio') then
      InstallPawnIO();
    if WizardIsTaskSelected('service') then
      RegisterService()
    else
      RemoveOurService(); // Önceki kurulumda seçilip şimdi kaldırıldıysa
  end;
end;

function NeedRestart(): Boolean;
begin
  Result := PawnIONeedsRestart;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RemoveOurService(); // Dosyalar silinmeden önce hizmeti durdur ve kaldır
  if CurUninstallStep = usPostUninstall then
    SuppressibleMsgBox(CustomMessage('UninstallNote'), mbInformation, MB_OK, IDOK);
end;
