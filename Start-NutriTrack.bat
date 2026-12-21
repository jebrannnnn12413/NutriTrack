@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || goto wrongfolder
if not exist "studio.py" goto wrongfolder
if not exist "requirements-full.txt" goto wrongfolder
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "CHECK=import sys,struct,venv; sys.exit(0 if sys.implementation.name=='cpython' and (3,10) <= sys.version_info[:2] <= (3,14) and struct.calcsize('P')==8 else 1)"
set "ENV_DIR=.venv"
if not exist ".venv" goto detect
if not exist ".venv\Scripts\python.exe" goto usealternate
".venv\Scripts\python.exe" -I -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto ready

:usealternate
echo Existing .venv cannot be used. Keeping it intact.
set "ENV_DIR=.venv-nutritrack"
if not exist ".venv-nutritrack" goto detect
if not exist ".venv-nutritrack\Scripts\python.exe" goto badenv
".venv-nutritrack\Scripts\python.exe" -I -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto ready
goto badenv

:detect
echo Looking for a 64-bit Python installation...
set "RUNTIME="
for %%V in (3.12 3.11 3.13 3.10 3.14) do if not defined RUNTIME call :probe py -%%V
if not defined RUNTIME call :probe py
if not defined RUNTIME call :probe python
if not defined RUNTIME call :probe python3
if not defined RUNTIME goto missing
echo Creating %ENV_DIR% with %RUNTIME% ...
%RUNTIME% -I -m venv "%ENV_DIR%"
if errorlevel 1 goto badenv

:ready
set "EXE=%ENV_DIR%\Scripts\python.exe"
"%EXE%" -I -c "import sys; print('Using Python', sys.version.split()[0], 'at', sys.executable)"
if errorlevel 1 goto badenv
if exist "%ENV_DIR%\nutritrack-studio-v8-ready" goto launch
if defined NT_CORE_ONLY if exist "%ENV_DIR%\nutritrack-core-v8-ready" goto launch
echo Installing the tracker. The first setup needs an internet connection.
"%EXE%" -m pip install -r requirements.txt
if errorlevel 1 goto packages
echo installed>"%ENV_DIR%\nutritrack-core-v8-ready"
if defined NT_CORE_ONLY goto launch
echo Installing image recognition and semantic search. This may take several minutes.
"%EXE%" -m pip install -r requirements-full.txt
if errorlevel 1 goto core
echo installed>"%ENV_DIR%\nutritrack-studio-v8-ready"
goto launch

:core
echo Optional AI installation failed. Starting the core tracker.
echo The launcher will retry the optional packages next time.

:launch
"%EXE%" studio.py
if errorlevel 1 goto appfailed
exit /b 0

:probe
%* -I -c "%CHECK%" >nul 2>&1
if not errorlevel 1 set "RUNTIME=%*"
exit /b 0

:missing
echo No usable 64-bit CPython 3.10 through 3.14 was found.
echo Python installations visible to the launcher:
py -0p 2>nul
echo To install Python 3.12, open PowerShell and run:
echo winget install --exact --id Python.Python.3.12 --architecture x64
echo After setup, close this window and double-click this file again.
goto stop

:wrongfolder
echo Extract the entire NutriTrack ZIP first. Put this launcher beside studio.py and requirements-full.txt.
goto stop

:badenv
echo The virtual environment could not start. Check the messages above.
echo Try a fresh extraction in a short, writable path such as your Documents folder.
echo Keep your previous folder and data safe.
goto stop

:packages
echo Core dependency installation failed. Check the pip error above.
goto stop

:appfailed
echo NutriTrack stopped with an error. Check the traceback above.
:stop
pause
exit /b 1
