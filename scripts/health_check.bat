@echo off
setlocal
title UniSync - System Health Check

cd /d "%~dp0\.."

cls
:: Detect Python executable
set "PYTHON_EXE="
if exist "%CD%\.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
) else (
    set "PYTHON_EXE=python.exe"
)

"%PYTHON_EXE%" "%CD%\uni_sync.py" --health
set "EXIT_CODE=%ERRORLEVEL%"

echo.
echo Press any key to close this window...
pause >nul
exit /b %EXIT_CODE%
