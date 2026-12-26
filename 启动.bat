@echo off
chcp 936 >nul
set "PYTHONIOENCODING=cp936:replace"
cd /d "%~dp0"
title 智能文本情感分析评论系统
set "PY=%~dp0..\py38env\python.exe"
if not exist "%PY%" set "PY=python"
echo ============================================================
echo   智能文本情感分析评论系统
echo   正在启动，请保持本窗口打开
echo   浏览器访问： http://127.0.0.1:5000
echo   默认账号：admin / 123456
echo ============================================================
echo.
"%PY%" app.py
echo.
echo 服务已停止。按任意键关闭窗口。
pause >nul
