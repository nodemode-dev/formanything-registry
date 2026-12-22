@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
set "CFG="
set "OPEN=0"
set "CLEAN=0"
:parse
if "%~1"=="" goto parsed
if /i "%~1"=="--no-install" ( shift & goto parse )
if /i "%~1"=="--install" ( shift & goto parse )
if /i "%~1"=="--open" ( set "OPEN=1" & shift & goto parse )
if /i "%~1"=="--clean" ( set "CLEAN=1" & shift & goto parse )
if /i "%~1"=="--config" (
  if "%~2"=="" goto usage
  set CFG=!CFG! --config "%~2"
  shift & shift & goto parse
)
goto usage
:usage
echo build_app.bat [--no-install] [--install] [--open] [--clean] [--config FILE]
echo   builds the FormStarter desktop app from this folder, start to finish
echo   --config FILE is passed to tauri build exactly as given
exit /b 2
:parsed
echo.
echo [formstarter] == checking the tools
call setup\stack.bat tools || exit /b 1
where node >nul 2>nul || ( echo [formstarter] error: Node 22.12 or newer is required & exit /b 1 )
node -e "const [a, b] = process.versions.node.split('.').map(Number); process.exit(a > 22 || (a === 22 && b >= 12) ? 0 : 1)" || ( echo [formstarter] error: Node 22.12 or newer is required & exit /b 1 )
where cargo >nul 2>nul || ( echo [formstarter] error: Rust is missing, install it from https://rustup.rs & exit /b 1 )
where rustc >nul 2>nul || ( echo [formstarter] error: rustc is missing, install it from https://rustup.rs & exit /b 1 )

echo [formstarter] == installing the engine and the window
call setup\stack.bat ready >nul 2>nul || goto doinstall
if not exist frontend\node_modules goto doinstall
goto skipinstall
:doinstall
call setup\install_all.bat || exit /b 1
:skipinstall
echo [formstarter] == installing the desktop packages
call setup\install_desktop.bat || exit /b 1

if "%CLEAN%"=="1" (
  echo [formstarter] == cleaning earlier builds
  pushd src-tauri
  cargo clean
  popd
  call setup\stack.bat clean
)

echo [formstarter] == building the window
call setup\build_frontend.bat || exit /b 1
echo [formstarter] == building the engine
call setup\freeze_backend.bat || exit /b 1

echo [formstarter] == building the desktop app
call frontend\node_modules\.bin\tauri.cmd build !CFG!
if errorlevel 1 (
  echo [formstarter] error: tauri build failed
  exit /b 1
)
echo [formstarter] bundles are in src-tauri\target\release\bundle
if "%OPEN%"=="1" if exist src-tauri\target\release\formstarter.exe start "" src-tauri\target\release\formstarter.exe
exit /b 0
