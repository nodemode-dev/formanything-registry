@echo off
setlocal
cd /d "%~dp0.."
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
start "FormStarter engine" cmd /k "cd /d %cd% && setup\boot_backend.bat"
start "FormStarter frontend" cmd /k "cd /d %cd% && setup\boot_frontend.bat"
echo [formstarter] frontend http://localhost:6280 and engine http://127.0.0.1:%FORMSTARTER_PORT%
exit /b 0
