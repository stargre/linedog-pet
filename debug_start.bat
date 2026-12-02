@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo [ERROR] Missing project .venv. See docs\APP_NOTIFICATIONS.md
  pause
  exit /b 1
)
"%PY%" "LineDogPetv2.8.3\main.py"
echo.
echo Process finished. If another pet is running, single-instance protection exits normally.
pause
