@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run: python -m venv .venv
  echo Then: .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
  exit /b 1
)
set "LINEDOG_SERVER_DB=%~dp0.dev-profiles\server\remote.db"
".venv\Scripts\python.exe" -m uvicorn server.main:create_app --factory --host 127.0.0.1 --port 8765 --workers 1 --ws-max-size 16384
