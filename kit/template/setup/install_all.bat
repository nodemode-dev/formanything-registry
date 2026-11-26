@echo off
setlocal
cd /d "%~dp0.."
if not "%~1"=="" if /i not "%~1"=="--lite" ( echo [formstarter] error: install takes no argument but --lite, not %~1 1>&2 & exit /b 1 )
echo [formstarter] installing the engine
call setup\install_backend.bat || exit /b 1
echo [formstarter] installing the window
call setup\install_frontend.bat || exit /b 1
echo [formstarter] done. Boot with formstarter.bat
exit /b 0
