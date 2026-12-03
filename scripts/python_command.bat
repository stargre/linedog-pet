@echo off
rem Discover Python without depending on a developer-specific installation path.
set "LINEDOG_PYTHON="
if exist "%~dp0..\.venv\Scripts\python.exe" (
  set LINEDOG_PYTHON="%~dp0..\.venv\Scripts\python.exe"
  exit /b 0
)
py -3.12 -c "import sys; assert sys.version_info[:2] == (3,12)" >nul 2>&1
if not errorlevel 1 (
  set "LINEDOG_PYTHON=py -3.12"
  exit /b 0
)
python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
if not errorlevel 1 (
  set "LINEDOG_PYTHON=python"
  exit /b 0
)
echo [ERROR] Install Python 3.12 64-bit from python.org, including the Python launcher.
exit /b 1
