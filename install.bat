@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ====================================================
echo   荒漠屠夫主题桌面宠物 - 一键安装与启动
echo ====================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+ 并勾选 Add Python to PATH。
    pause
    exit /b 1
)

echo [1/4] 正在安装运行依赖 (PyQt6, numpy, Pillow)...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络连接或 pip 源。
    pause
    exit /b 1
)

echo.
echo [2/4] 正在尝试安装可选语音依赖 edge-tts (失败可跳过)...
python -m pip install edge-tts --quiet >nul 2>nul

echo.
echo [3/4] 正在初始化本地运行资源...
python setup_assets.py --check-lol
if errorlevel 1 (
    echo [错误] 资源初始化失败。
    pause
    exit /b 1
)

echo.
set /p MKSHORT="是否创建桌面快捷方式？(Y/n): "
if /i not "%MKSHORT%"=="n" (
    powershell -NoProfile -Command "$proj = (Get-Location).Path; $wsh = New-Object -ComObject WScript.Shell; $sc = $wsh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) '荒漠屠夫桌宠.lnk')); $sc.TargetPath = \"$env:SystemRoot\System32\wscript.exe\"; $sc.Arguments = \"`\"$proj\start_silent.vbs`\"\"; $sc.WorkingDirectory = $proj; $ico = \"$proj\assets\icons\renekton.ico\"; if (Test-Path $ico) { $sc.IconLocation = \"$ico,0\" }; $sc.Save()"
    echo 已创建桌面快捷方式：荒漠屠夫桌宠.lnk
)

echo.
echo [4/4] 正在启动桌宠...
start "" wscript.exe "%~dp0start_silent.vbs"
echo 完成！如需退出或导入自定义 GLB 模型/本机语音，请在桌宠上右键操作。
timeout /t 4 >nul
