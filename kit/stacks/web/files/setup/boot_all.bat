@echo off
setlocal
cd /d "%~dp0.."
echo [formstarter] open the window at http://localhost:6280 (the engine is in the page; this browser keeps the notes)
call setup\boot_frontend.bat
exit /b %ERRORLEVEL%
