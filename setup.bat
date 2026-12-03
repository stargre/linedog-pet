@echo off
call "%~dp0start.bat" --setup-only
if errorlevel 1 exit /b 1
pause
