@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
set "ENGINE=%CD%\engine\target\release\formstarter-engine.exe"
if /i "%~1"=="ready" goto :ready
if /i "%~1"=="run" goto :run
if /i "%~1"=="python" goto :python
if /i "%~1"=="serve" goto :serve
if /i "%~1"=="built" goto :built
if /i "%~1"=="tools" goto :tools
if /i "%~1"=="doctor" goto :doctor
if /i "%~1"=="clean" goto :clean
echo [formstarter] error: setup\stack.bat takes ready, run, python, serve, built, tools, doctor or clean 1>&2
exit /b 2
:ready
call :compile
exit /b %ERRORLEVEL%
:compile
where cargo >nul 2>nul || goto :nocargo
set "CARGO_TARGET_DIR="
pushd engine
cargo build --release --locked --quiet 1>&2
if errorlevel 1 ( popd & echo [formstarter] error: the engine did not compile 1>&2 & exit /b 1 )
popd
exit /b 0
:nocargo
if exist "%ENGINE%" exit /b 0
echo [formstarter] error: the engine is not installed: install Rust 1.88 or newer from https://rustup.rs, then run formstarter.bat install 1>&2
exit /b 1
:run
call :compile || exit /b 1
"%ENGINE%" --words %*
exit /b %ERRORLEVEL%
:python
set "PY=python"
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && goto :python_run
set "PY=py"
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && goto :python_run
echo [formstarter] error: Python 3.12 or newer is required for the agents kit 1>&2
exit /b 1
:python_run
%PY% setup\stack.py %*
exit /b %ERRORLEVEL%
:serve
call :compile || exit /b 1
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
if /i "%~2"=="--reload" echo [formstarter] the engine is a compiled program and does not reload: after a change, stop it and start it again
"%ENGINE%" --port %FORMSTARTER_PORT%
exit /b %ERRORLEVEL%
:built
if exist src-tauri\engine\formstarter-engine.exe exit /b 0
exit /b 1
:tools
where cargo >nul 2>nul && exit /b 0
echo [formstarter] error: Rust 1.88 or newer is required: https://rustup.rs 1>&2
exit /b 1
:doctor
set "FAIL=0"
where cargo >nul 2>nul && ( echo   ok     rust for the engine ) || ( echo   FAIL   rust, Rust 1.88 or newer is required: https://rustup.rs & set "FAIL=1" )
if exist "%ENGINE%" ( echo   ok     engine program ) else ( echo   warn   engine program, run formstarter.bat install )
where python >nul 2>nul && ( echo   ok     python for the agents kit ) || ( echo   warn   python, the agents kit needs Python 3.12 or newer )
exit /b %FAIL%
:clean
if exist src-tauri\engine rmdir /s /q src-tauri\engine
if /i "%~2"=="--all" if exist engine\target rmdir /s /q engine\target
exit /b 0
