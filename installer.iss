; 行测·逻辑填空 刷题悬浮窗 —— 安装脚本（Inno Setup 6）
#define MyAppName "逻辑填空"
#define MyAppVersion "1.0.0"
#define MyAppExeName "LogicFillPractice.exe"
#define MyAppPublisher "2974531402"

[Setup]
AppId={{7A3F9E2B-6C41-4D2A-9B55-1C8E5F0A4D77}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\LogicFillPractice
DefaultGroupName={#MyAppName}
OutputDir=dist
OutputBaseFilename=LogicFillPractice_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
CloseApplications=yes

[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即运行 {#MyAppName}"; Flags: nowait postinstall skipifsilent
