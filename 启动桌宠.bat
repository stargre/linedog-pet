@echo off
rem LineDogPet launcher - project .venv with dependency preflight
setlocal
cd /d "%~dp0"
call "%~dp0scripts\check_client_env.bat"
if errorlevel 1 (
  pause
  exit /b 1
)
set "APP=%~dp0LineDogPetv2.8.3\main.py"
if not exist "%APP%" goto :noapp
start "" "%PYW%" "%APP%"
exit /b 0
:noapp
echo [ERROR] entry not found: %APP%
pause
exit /b 1
