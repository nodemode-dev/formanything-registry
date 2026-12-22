@echo off
setlocal
cd /d "%~dp0.."
if not exist frontend\dist\index.html ( call setup\build_frontend.bat || exit /b 1 )
cd frontend
echo [formstarter] the built page is at http://localhost:6281
call npm run preview
exit /b %ERRORLEVEL%
