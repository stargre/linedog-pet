@echo off
setlocal
cd /d "%~dp0"
call "%~dp0scripts\python_command.bat"
if errorlevel 1 goto :end
%LINEDOG_PYTHON% "%~dp0run.py" %*
:end
pause
