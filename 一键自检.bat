@echo off
chcp 936 >nul
set "PYTHONIOENCODING=cp936:replace"
cd /d "%~dp0"
title 智能文本情感分析评论系统 · 自检
set "PY=%~dp0..\py38env\python.exe"
if not exist "%PY%" set "PY=python"

echo ============================================================
echo   智能文本情感分析评论系统 · 一键自检
echo ============================================================
echo.
echo   1  快速自检：只测算法 11 项，不动数据库（推荐，随时可跑）
echo   2  完整自检：真实启动服务，逐项验证 46 个接口
echo       ！会重置演示数据，且需先关闭正在运行的「启动.bat」窗口
echo   3  退出
echo.
set "CH=%~1"
if not "%CH%"=="" goto dispatch
set /p "CH=请输入 1 / 2 / 3 后回车： "
:dispatch
if "%CH%"=="1" goto quick
if "%CH%"=="2" goto full
goto end

:quick
echo.
echo ---------- 算法单元测试 ----------
"%PY%" tests\test_analyzer.py
goto done

:full
echo.
echo 正在检查 5000 端口占用情况...
netstat -ano | findstr ":5000" | findstr "LISTENING" >nul
if errorlevel 1 goto portfree
echo.
echo [提示] 5000 端口已被占用，说明「启动.bat」的服务还在跑。
echo        请先关掉那个黑色窗口，否则端口冲突会导致自检失败。
set "GO="
set /p "GO=已关闭请输入 y 继续，其他键取消： "
if /i not "%GO%"=="y" goto done

:portfree
echo.
echo [注意] 完整自检会重置演示数据：你自己新增的评论会被清空，
echo        数据库恢复成初始 35 条示例评论。
set "GO2="
set /p "GO2=确认请输入 y，其他键取消： "
if /i not "%GO2%"=="y" goto done
echo.
echo ---------- 端到端自检（约 20 秒） ----------
"%PY%" tests\e2e_check.py
goto done

:done
echo.
echo ============================================================
echo   自检结束。请看上面的 PASS / FAIL 汇总。
echo   详细验收步骤见：验收清单.md
echo ============================================================
if "%~1"=="" pause >nul

:end
