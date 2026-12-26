@echo off
setlocal
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install_GurenLagun.ps1" %*
if errorlevel 1 (
  echo.
  echo Installation failed. Check messages above.
  pause
  exit /b 1
)
exit /b 0
