@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\build_exe.ps1" %*
if errorlevel 1 (
  echo [ERROR] Build failed. See the output above.
  pause
  exit /b 1
)
echo [OK] Double-click dist\LineDogPet.exe to start.
pause
