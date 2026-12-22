@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ====================================================
echo   荒漠屠夫 · 雷克顿桌面宠物 - 一键安装与启动
echo ====================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+ 并勾选 Add Python to PATH。
    pause
    exit /b 1
)

echo [1/2] 正在安装运行依赖 (PyQt6, numpy, Pillow)...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络或 pip 源。
    pause
    exit /b 1
)

echo.
echo [2/2] 正在准备桌面快捷方式并启动...
set /p MKSHORT="是否创建桌面快捷方式？(Y/n): "
if /i not "%MKSHORT%"=="n" (
    python -c "import setup_assets; setup_assets.create_desktop_shortcut()"
)

echo.
echo 正在启动雷克顿桌宠...
start "" wscript.exe "%~dp0start_silent.vbs"
echo 启动完成！右键点击雷克顿可打开技能、音量、大小与文件摧毁设置菜单。
timeout /t 3 >nul
