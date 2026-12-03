@echo off
setlocal
cd /d "%~dp0"
call "%~dp0scripts\python_command.bat"
if errorlevel 1 goto :failed
%LINEDOG_PYTHON% "%~dp0run.py" --setup-only
if errorlevel 1 goto :failed
if /i "%~1"=="--setup-only" exit /b 0
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0src\launch.py" %*
exit /b 0
:failed
echo [ERROR] Could not start LineDogPet. See the error above and DEPLOY.md.
pause
exit /b 1
