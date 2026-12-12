@echo off
setlocal
:: Change directory to project root
cd /d "%~dp0\.."

:: Detect Python executable
set "PYTHON_EXE="
if exist "%CD%\.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
) else (
    set "PYTHON_EXE=python.exe"
)

:: Run non-interactively for Task Scheduler
"%PYTHON_EXE%" "%CD%\uni_sync.py"
exit /b %ERRORLEVEL%
