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
if "%~1"=="" (
 echo Close Studio and drag your backup .db file onto Restore-NutriTrack.bat.
 pause
 exit /b 1
)
echo This restores all accounts. The current database will be backed up first.
echo Source "%~f1"
choice /m "Is Studio closed and do you want to restore this backup"
if errorlevel 2 exit /b 1
if not errorlevel 1 exit /b 1
"%EXE%" scripts\diary_backup.py --restore "%~f1"
if errorlevel 1 echo Operation failed. Read the message above.
pause
