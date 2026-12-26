@echo off
chcp 936 >nul
set "PYTHONIOENCODING=cp936:replace"
cd /d "%~dp0"
title 安装项目依赖
set "PY=%~dp0..\py38env\python.exe"
if not exist "%PY%" set "PY=python"
echo 使用解释器： "%PY%"
"%PY%" -V
echo.
echo 正在安装 requirements.txt 中锁定的版本（Python 3.8 专用）...
"%PY%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
echo.
echo 安装完成。可运行 初始化数据.bat 灌入演示数据，再运行 启动.bat。
pause
