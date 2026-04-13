@echo off
chcp 65001 >nul
title MinerU PDF 解析工具 - 安装向导

echo ========================================
echo   MinerU PDF 解析工具 安装向导
echo ========================================
echo.

cd /d "%~dp0"

echo [步骤 1/3] 检查 Python 版本...
python --version
echo.

echo [步骤 2/3] 安装 GUI 依赖...
pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple
echo.

echo [步骤 3/3] 检查 MinerU 安装状态...
pip show mineru >nul 2>&1
if errorlevel 1 (
    echo [提示] MinerU 未安装
    echo.
    set /p install_mineru="是否现在安装 MinerU？(Y/N): "
    if /i "%install_mineru%"=="Y" (
        echo.
        echo [安装] 正在安装 MinerU（这可能需要几分钟）...
        pip install uv -i https://mirrors.aliyun.com/pypi/simple
        uv pip install -U "mineru[all]" --system -i https://mirrors.aliyun.com/pypi/simple
        echo.
        echo [完成] MinerU 安装完成
    )
) else (
    echo [OK] MinerU 已安装
)
echo.

echo ========================================
echo   安装完成！
echo ========================================
echo.
echo 使用方法：
echo   1. 双击 start.bat 启动应用
echo   2. 或运行: python app.py
echo.
pause
