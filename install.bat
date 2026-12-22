@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ====================================================
echo   荒漠屠夫 · 雷克顿桌面宠物 - 安装与启动向导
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
echo [2/2] 正在安装本地语音提取与可选 TTS 依赖 (zstandard, xxhash, edge-tts)...
python -m pip install zstandard xxhash edge-tts --quiet >nul 2>nul

echo.
echo 正在打开向导 / 启动桌宠...
start "" wscript.exe "%~dp0start_silent.vbs"
timeout /t 2 >nul
