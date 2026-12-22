@echo off
setlocal
cd /d "%~dp0.."
call setup\stack.bat tools || exit /b 1
where cargo >nul 2>nul || ( echo [formstarter] Rust is not installed, get it from https://rustup.rs & exit /b 1 )
if not exist frontend\node_modules\.bin\tauri.cmd ( call setup\install_frontend.bat || exit /b 1 )
echo [formstarter] desktop toolchain ready
exit /b 0
