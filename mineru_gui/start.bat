@echo off
chcp 65001 >nul
title MinerU PDF 解析工具

echo ========================================
echo   MinerU PDF 解析工具 启动器
echo ========================================
echo.

cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10-3.13
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

pip show customtkinter >nul 2>&1
if errorlevel 1 (
    echo [提示] 正在安装依赖...
    pip install customtkinter -i https://mirrors.aliyun.com/pypi/simple
    echo.
)

echo [启动] 正在启动应用...
python app.py

if errorlevel 1 (
    echo.
    echo [错误] 应用启动失败
    pause
)
