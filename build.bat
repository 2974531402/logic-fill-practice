@echo off
rem 一键打包：安装 PyInstaller -> 生成单文件 exe -> 用 Inno Setup 生成安装程序
cd /d "%~dp0"

where python >nul 2>nul || (echo [错误] 未找到 python & pause & exit /b 1)

echo [1/3] 安装 PyInstaller...
python -m pip install pyinstaller || (echo PyInstaller 安装失败 & pause & exit /b 1)

echo [2/3] 打包 exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name LogicFillPractice main.py
if errorlevel 1 (echo 打包失败 & pause & exit /b 1)

echo [3/3] 生成安装程序...
set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
if exist "C:\Program Files (x86)\Inno Setup 7\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 7\ISCC.exe"
if exist "C:\Program Files\Inno Setup 7\ISCC.exe" set "ISCC=C:\Program Files\Inno Setup 7\ISCC.exe"
if defined ISCC (
    "%ISCC%" installer.iss
) else (
    echo [提示] 未安装 Inno Setup，跳过安装包生成；dist\LogicFillPractice.exe 已可用。
)

echo.
echo 完成！产物在 dist\ 目录下。
pause
