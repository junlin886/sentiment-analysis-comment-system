@echo off
chcp 936 >nul
set "PYTHONIOENCODING=cp936:replace"
cd /d "%~dp0"
title 初始化数据库与演示数据
set "PY=%~dp0..\py38env\python.exe"
if not exist "%PY%" set "PY=python"
echo 1. 仅初始化并补充示例数据（保留已有分析记录）
echo 2. 清空重建数据库并重新灌入示例数据
echo.
set /p choice=请输入序号后回车（默认 1）：
if "%choice%"=="2" (
  "%PY%" init_db.py --reset
) else (
  "%PY%" init_db.py
)
echo.
pause
