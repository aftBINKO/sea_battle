; Установщик для Windows, Inno Setup 7. Собирает его tools/pack.py — он же
; передаёт версию и папку с готовой игрой:
;   ISCC /DVersion=1.4 /DGame="...\Sea Battle" /DOutput="..." /DName="..." setup.iss

[Setup]
; Номер программы — как у вышедшей 1.3. Взят из самого её Setup.exe: в
; репозитории лежал скрипт версии постарше, и номер в нём другой
AppId={{C8E139E3-2A02-4635-B882-E9438F5958C5}
AppName=Sea Battle
AppVersion={#Version}
AppPublisher=zeroFantasy
AppPublisherURL=https://github.com/aftBINKO/sea_battle
AppSupportURL=https://discord.gg/scu923dpdA
AppUpdatesURL=https://github.com/aftBINKO/sea_battle/releases

; Ставим для одного игрока и без прав администратора: игре они не нужны, а
; окно Windows с вопросом о них пугает
PrivilegesRequired=lowest
DefaultDirName={autopf}\Sea Battle
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\Sea Battle.exe
UninstallDisplayName=Sea Battle

SetupArchitecture=x64
MinVersion=10.0

OutputDir={#Output}
OutputBaseFilename={#Name}
SetupIconFile=..\..\data\img\SeaBattleIcon.ico
Compression=lzma2/max
SolidCompression=yes

WizardStyle=modern dynamic
WizardImageFile=side.png
WizardSmallImageFile=corner.png

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
russian.RemoveOld=Найдена прежняя версия Sea Battle. Удалить её?%n%nСохранения и достижения останутся. Windows спросит разрешение: прежняя версия ставилась для всех пользователей.
english.RemoveOld=An older version of Sea Battle was found. Remove it?%n%nYour saves and achievements will be kept. Windows will ask for permission, because the older version was installed for all users.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Внутренности прошлой сборки: файл, которого в новой нет, остался бы навсегда
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Game}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Sea Battle"; Filename: "{app}\Sea Battle.exe"
Name: "{autodesktop}\Sea Battle"; Filename: "{app}\Sea Battle.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Sea Battle.exe"; Description: "{cm:LaunchProgram,Sea Battle}"; Flags: nowait postinstall skipifsilent

[Code]
const
  Programs = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\';
  Key13 = '{C8E139E3-2A02-4635-B882-E9438F5958C5}_is1';
  Key11 = '{E4899F41-6EA4-4108-820D-C35996BB46B3}_is1';

{ 1.3 и старше ставились для всех пользователей, в C:\Games. Эта версия
  ставится рядом, в папку игрока, и сама прежнюю не заменит: остались бы две
  игры и два ярлыка. Поэтому зовём её собственный деинсталлятор. Сохранения он
  не трогает — они лежат в «Документах», и ставил их не он. }
function OldUninstaller(Key: String): String;
begin
  if not RegQueryStringValue(HKLM32, Programs + Key, 'UninstallString', Result) then
    if not RegQueryStringValue(HKLM64, Programs + Key, 'UninstallString', Result) then
      Result := '';
  Result := RemoveQuotes(Result);
  if (Result <> '') and not FileExists(Result) then
    Result := '';
end;

procedure RemoveOld(Uninstaller: String);
var
  Code: Integer;
begin
  if Uninstaller = '' then
    Exit;

  { Отказался от прав или не удалилась — ставим всё равно: прежняя версия новой
    не мешает, а убрать её можно и потом }
  if ShellExec('runas', Uninstaller, '/SILENT /NORESTART /SUPPRESSMSGBOXES', '', SW_SHOW, ewWaitUntilTerminated, Code) then
    Log(Format('Прежняя версия: деинсталлятор вернул %d', [Code]))
  else
    Log(Format('Прежняя версия не удалена: %s', [SysErrorMessage(Code)]));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if (OldUninstaller(Key13) = '') and (OldUninstaller(Key11) = '') then
    Exit;

  if SuppressibleMsgBox(CustomMessage('RemoveOld'), mbConfirmation, MB_YESNO, IDYES) <> IDYES then
    Exit;

  RemoveOld(OldUninstaller(Key13));
  RemoveOld(OldUninstaller(Key11));
end;
