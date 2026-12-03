@echo off
set "PY=%~dp0..\.venv\Scripts\python.exe"
set "PYW=%~dp0..\.venv\Scripts\pythonw.exe"
if not exist "%PY%" (
  echo [ERROR] Missing project .venv. See docs\APP_NOTIFICATIONS.md
  exit /b 1
)
"%PY%" -c "import PyQt6.QtWidgets, requests, jsonschema, keyring" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Missing client dependencies. Run from the project folder:
  echo .venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements/runtime.txt
  echo Then retry this launcher. Use debug_start.bat to see full errors.
  exit /b 1
)
exit /b 0
