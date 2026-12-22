@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
set "PY=%CD%\backend\venv\Scripts\python.exe"
if /i "%~1"=="ready" goto :ready
if /i "%~1"=="run" goto :run
if /i "%~1"=="python" goto :python
if /i "%~1"=="serve" goto :serve
if /i "%~1"=="built" goto :built
if /i "%~1"=="tools" goto :tools
if /i "%~1"=="doctor" goto :doctor
if /i "%~1"=="clean" goto :clean
echo [formstarter] error: setup\stack.bat takes ready, run, python, serve, built, tools, doctor or clean 1>&2
exit /b 2
:ready
if exist "%PY%" exit /b 0
echo [formstarter] error: the engine is not installed, run formstarter.bat install 1>&2
exit /b 1
:run
:python
if not exist "%PY%" goto :ready
"%PY%" setup\stack.py %*
exit /b %ERRORLEVEL%
:serve
if not exist "%PY%" goto :ready
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
set "WATCH="
if "%FORMSTARTER_RELOAD%"=="1" set "WATCH=--reload --reload-dir app"
if /i "%~2"=="--reload" set "WATCH=--reload --reload-dir app"
cd backend
"%PY%" -m uvicorn app.main:app %WATCH% --host 127.0.0.1 --port %FORMSTARTER_PORT%
exit /b %ERRORLEVEL%
:built
if exist src-tauri\engine\formstarter-engine.exe exit /b 0
exit /b 1
:tools
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && exit /b 0
py -3.12 -c "import sys" >nul 2>nul && exit /b 0
echo [formstarter] error: Python 3.12 or newer is required 1>&2
exit /b 1
:doctor
set "FAIL=0"
where py >nul 2>nul && ( echo   ok     python launcher ) || ( where python >nul 2>nul && ( echo   ok     python ) || ( echo   FAIL   Python 3.12 or newer is required & set "FAIL=1" ) )
if exist "%PY%" ( echo   ok     engine venv ) else ( echo   warn   engine venv, run formstarter.bat install )
if not exist "%PY%" ( echo   warn   pyinstaller, freezing the engine needs formstarter.bat install-desktop ) else ( "%PY%" -m PyInstaller --version >nul 2>nul && ( echo   ok     pyinstaller in the engine venv ) || ( echo   warn   pyinstaller, freezing the engine needs formstarter.bat install-desktop ) )
exit /b %FAIL%
:clean
for %%p in (backend\build backend\dist-engine src-tauri\engine) do if exist %%p rmdir /s /q %%p
if /i "%~2"=="--all" if exist backend\venv rmdir /s /q backend\venv
exit /b 0
