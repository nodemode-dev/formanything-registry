@echo off
setlocal
cd /d "%~dp0.."
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
if "%FORMSTARTER_PORT%"=="6280" goto :clash
if "%FORMSTARTER_PORT%"=="6281" goto :clash
start "FormStarter engine" cmd /k "cd /d %cd% && setup\boot_backend.bat"
start "FormStarter frontend" cmd /k "cd /d %cd% && setup\boot_frontend.bat"
echo [formstarter] frontend http://localhost:6280 and engine http://127.0.0.1:%FORMSTARTER_PORT%
exit /b 0
:clash
echo [formstarter] error: FORMSTARTER_PORT is %FORMSTARTER_PORT%, a port the window takes: 6280 for the window, 6281 for its preview. Unset FORMSTARTER_PORT to use 8280, or set it to another free port.
exit /b 1
