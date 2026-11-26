@echo off
setlocal
cd /d "%~dp0..\frontend"
if not exist node_modules ( echo [formstarter] window packages missing, run formstarter.bat install & exit /b 1 )
if not defined FORMSTARTER_BACKEND_PORT if defined FORMSTARTER_PORT set "FORMSTARTER_BACKEND_PORT=%FORMSTARTER_PORT%"
call npm run dev
exit /b %ERRORLEVEL%
