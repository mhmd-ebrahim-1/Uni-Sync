@echo off
setlocal enabledelayedexpansion
title UniSync - Manual Synchronization

:: Change directory to project root
cd /d "%~dp0\.."

cls
echo ======================================================
echo          UniSync - Manual Synchronization
echo ======================================================
echo.
echo [INIT] Project Root: %CD%
echo [INIT] Starting UniSync...
echo.

:: Detect Python executable
set "PYTHON_EXE="
if exist "%CD%\.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
) else (
    set "PYTHON_EXE=python.exe"
)

echo [INIT] Using Python: %PYTHON_EXE%
echo.

:: Execute UniSync
"%PYTHON_EXE%" "%CD%\uni_sync.py" %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
echo ======================================================
if %EXIT_CODE% equ 0 (
    echo  UniSync Finished
    echo  Status: SUCCESS (Exit Code: 0)
) else (
    echo  UniSync Finished
    echo  Status: FAILED / ATTENTION REQUIRED (Exit Code: %EXIT_CODE%)
)
echo ======================================================
echo.
echo Press any key to close this window...
pause >nul
exit /b %EXIT_CODE%
