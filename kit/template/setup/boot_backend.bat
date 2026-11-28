@echo off
setlocal
cd /d "%~dp0..\backend"
if not exist venv\Scripts\activate.bat ( echo [formstarter] engine venv missing, run formstarter.bat install & exit /b 1 )
call venv\Scripts\activate.bat
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
set "WATCH="
if "%FORMSTARTER_RELOAD%"=="1" set "WATCH=--reload --reload-dir app"
if /i "%~1"=="--reload" set "WATCH=--reload --reload-dir app"
python -m uvicorn app.main:app %WATCH% --host 127.0.0.1 --port %FORMSTARTER_PORT%
exit /b %ERRORLEVEL%
