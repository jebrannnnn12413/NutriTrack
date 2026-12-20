@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
echo Close the NutriTrack server before continuing.
echo Your .env and diary stay on this PC.
pause
set "EXE=.venv\Scripts\python.exe"
if exist ".venv-nutritrack\Scripts\python.exe" set "EXE=.venv-nutritrack\Scripts\python.exe"
if not exist "%EXE%" (
  echo Run Start-Lite.bat once before updating.
  pause
  exit /b 1
)
(
  "%EXE%" scripts\update.py
  if errorlevel 1 (
    pause
    exit /b 1
  )
  pause
  exit /b 0
)
