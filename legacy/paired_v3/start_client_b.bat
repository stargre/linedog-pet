@echo off
cd /d "%~dp0"
call "%~dp0scripts\check_client_env.bat"
if errorlevel 1 (
  pause
  exit /b 1
)
set "LINEDOG_DATA_DIR=%~dp0.dev-profiles\b"
start "" ".venv\Scripts\pythonw.exe" "LineDogPetv2.8.3\main.py"
