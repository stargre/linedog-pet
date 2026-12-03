@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" linedog_character_kb\validate.py --require-schemas
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py" -v
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" tests\menu_smoke.py
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" tests\focus_smoke.py
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" tests\life_gui.py
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" tests\asset_gallery_smoke.py
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" tests\notifications_e2e.py
if not "%errorlevel%"=="0" exit /b 1
".venv\Scripts\python.exe" tests\wechat_names_e2e.py
