@echo off
setlocal
cd /d "%~dp0.."
call setup\stack.bat tools || exit /b 1
call setup\stack.bat ready || exit /b 1
echo [formstarter] engine compiled: engine\target\release\formstarter-engine.exe
exit /b 0
