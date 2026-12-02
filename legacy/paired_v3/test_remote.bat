@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py" -v
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" tests\remote_e2e.py
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" tests\menu_smoke.py
