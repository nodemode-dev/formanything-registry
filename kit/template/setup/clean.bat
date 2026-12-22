@echo off
setlocal
cd /d "%~dp0.."
for %%p in (frontend\dist src-tauri\target src-tauri\gen) do if exist %%p rmdir /s /q %%p
if exist build_app.log del /q build_app.log
call setup\stack.bat clean "%~1"
if /i "%~1"=="--all" if exist frontend\node_modules rmdir /s /q frontend\node_modules
echo [formstarter] clean
exit /b 0
