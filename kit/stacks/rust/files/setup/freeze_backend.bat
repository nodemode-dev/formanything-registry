@echo off
setlocal
cd /d "%~dp0.."
call setup\stack.bat tools || exit /b 1
call setup\stack.bat ready || exit /b 1
if exist src-tauri\engine rmdir /s /q src-tauri\engine
mkdir src-tauri\engine
copy /y engine\target\release\formstarter-engine.exe src-tauri\engine\formstarter-engine.exe >nul || exit /b 1
xcopy /e /i /y /q skills src-tauri\engine\skills >nul || exit /b 1
src-tauri\engine\formstarter-engine.exe --selfcheck || exit /b 1
echo [formstarter] engine folder ready: %CD%\src-tauri\engine
exit /b 0
