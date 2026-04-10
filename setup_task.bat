@echo off
chcp 65001 >nul
echo ========================================
echo  Keylol 慈善包采集 - 定时任务设置
echo ========================================
echo.

:: 获取当前目录和 Python 路径
set SCRIPT_DIR=%~dp0
set PYTHON_PATH=python

:: 创建每天 10:00 和 20:00 各执行一次的定时任务
echo 正在创建定时任务（每天 10:00 和 20:00 各执行一次）...
echo.

schtasks /create /tn "KeylolBundleTracker_AM" /tr "\"%PYTHON_PATH%\" \"%SCRIPT_DIR%scraper.py\"" /sc daily /st 10:00 /f
schtasks /create /tn "KeylolBundleTracker_PM" /tr "\"%PYTHON_PATH%\" \"%SCRIPT_DIR%scraper.py\"" /sc daily /st 20:00 /f

echo.
echo 定时任务已创建！
echo   - KeylolBundleTracker_AM: 每天 10:00
echo   - KeylolBundleTracker_PM: 每天 20:00
echo.
echo 如需删除任务，运行:
echo   schtasks /delete /tn "KeylolBundleTracker_AM" /f
echo   schtasks /delete /tn "KeylolBundleTracker_PM" /f
echo.
pause
