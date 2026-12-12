@echo off
cd /d "%~dp0"
call "%~dp0scripts\run_automatic.bat"
exit /b %ERRORLEVEL%
