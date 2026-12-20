@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "EXE=.venv\Scripts\python.exe"
if exist ".venv-nutritrack\Scripts\python.exe" set "EXE=.venv-nutritrack\Scripts\python.exe"
if not exist "%EXE%" (
 echo Run Start-Lite.bat once to install Python packages in this folder.
 pause
 exit /b 1
)
echo Backups include all accounts. Keep the .db file private.
"%EXE%" scripts\diary_backup.py
if errorlevel 1 echo Operation failed. Read the message above.
pause
