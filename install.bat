@echo off
setlocal
echo Menginstal MTA - Multi-Talent Agent...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
  echo.
  echo Instalasi gagal. Periksa pesan di atas.
  pause
  exit /b 1
)
echo.
pause
