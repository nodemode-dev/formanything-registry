@echo off
setlocal
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat ( echo [formstarter] backend venv missing, run formstarter.bat install & exit /b 1 )
call venv\Scripts\activate.bat
if not defined FORMSTARTER_HOST set "FORMSTARTER_HOST=127.0.0.1"
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
uvicorn app.main:app --reload --reload-dir app --host %FORMSTARTER_HOST% --port %FORMSTARTER_PORT%
