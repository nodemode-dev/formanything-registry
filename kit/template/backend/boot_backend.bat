@echo off
setlocal
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat ( echo [formstarter] backend venv missing, run formstarter.bat install & exit /b 1 )
call venv\Scripts\activate.bat
if not defined FORMSTARTER_HOST set "FORMSTARTER_HOST=127.0.0.1"
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
if "%FORMSTARTER_PORT%"=="6280" goto :clash
if "%FORMSTARTER_PORT%"=="6281" goto :clash
python -c "import socket; socket.socket().bind(('127.0.0.1', int('%FORMSTARTER_PORT%')))" 2>nul || goto :taken
set "WATCH="
if "%FORMSTARTER_RELOAD%"=="1" set "WATCH=--reload --reload-dir app"
if /i "%~1"=="--reload" set "WATCH=--reload --reload-dir app"
uvicorn app.main:app %WATCH% --host %FORMSTARTER_HOST% --port %FORMSTARTER_PORT%
exit /b %ERRORLEVEL%
:clash
echo [formstarter] error: FORMSTARTER_PORT is %FORMSTARTER_PORT%, a port the window takes: 6280 for the window, 6281 for its preview. Unset FORMSTARTER_PORT to use 8280, or set it to another free port.
exit /b 1
:taken
echo [formstarter] error: port %FORMSTARTER_PORT%, the engine's, is taken by another program or is not a port number. Stop that program, or set FORMSTARTER_PORT to a free port.
exit /b 1
