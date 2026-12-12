@echo off
setlocal
title UniSync - Windows Task Scheduler Setup

cd /d "%~dp0\.."

cls
echo ======================================================
echo     UniSync - Windows Task Scheduler Setup Helper
echo ======================================================
echo.
echo This script checks and prepares the Windows Task Scheduler configuration.
echo.
echo Target Script: "%CD%\scripts\run_automatic.bat"
echo Start In Directory: "%CD%"
echo.

echo --- Checking existing scheduled tasks ---
schtasks /query /tn "UniSync Auto Sync" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [INFO] Task "UniSync Auto Sync" already exists and is configured.
    schtasks /query /tn "UniSync Auto Sync" /fo LIST /v
) else (
    echo [INFO] Task "UniSync Auto Sync" is not currently registered.
    echo.
    echo To register the 24/7 automated task (runs every 2 hours), run this in CMD:
    echo.
    echo schtasks /create /tn "UniSync Auto Sync" /tr "%CD%\scripts\run_automatic.bat" /sc daily /st 00:00 /ri 120 /du 24:00 /f
)

echo.
echo ======================================================
echo Press any key to close...
pause >nul
