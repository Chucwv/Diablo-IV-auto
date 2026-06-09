; Inno Setup 脚本：把 build.bat 产出的 dist\暗黑4挂机 打成安装包
; 用法：装 Inno Setup (https://jrsoftware.org/isdl.php)，右键本文件 -> Compile
; 产出 安装包 在 Output\ 下，双击安装后桌面会有快捷方式，点开即 GUI

#define AppName "暗黑4挂机"
#define AppVer  "1.0"

[Setup]
AppName={#AppName}
AppVersion={#AppVer}
; 安装目录必须是纯英文！PyInstaller 启动器在中文路径下无法加载 python DLL
DefaultDirName={autopf}\D4Farm
DefaultGroupName={#AppName}
OutputBaseFilename={#AppName}_安装包
Compression=lzma2
SolidCompression=yes
; 程序需要管理员权限（模拟键鼠 / 全局热键）
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
DisableProgramGroupPage=yes

[Languages]
Name: "chs"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "dist\{#AppName}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Icons]
; 开始菜单 + 桌面快捷方式
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "立即运行"; Flags: nowait postinstall skipifsilent
