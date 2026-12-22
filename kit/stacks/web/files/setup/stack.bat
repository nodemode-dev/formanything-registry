@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
set "ENGINE=%CD%\src-tauri\agent\target\release\formstarter-agent.exe"
if /i "%~1"=="ready" goto :ready
if /i "%~1"=="run" goto :run
if /i "%~1"=="python" goto :python
if /i "%~1"=="serve" goto :serve
if /i "%~1"=="built" exit /b 0
if /i "%~1"=="tools" exit /b 0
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
pushd src-tauri\agent
cargo build --release --locked --quiet 1>&2
if errorlevel 1 ( popd & echo [formstarter] error: the agent program did not compile 1>&2 & exit /b 1 )
popd
exit /b 0
:nocargo
if exist "%ENGINE%" exit /b 0
echo [formstarter] error: the MCP server and the command line need Rust 1.82 or newer when they run from source: https://rustup.rs 1>&2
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
echo [formstarter] error: this app has no engine process: the engine is in the window, frontend\src\engine. Run formstarter.bat frontend 1>&2
exit /b 1
:doctor
if exist "%ENGINE%" ( echo   ok     agent program ) else ( echo   warn   agent program, the MCP server from source needs Rust 1.82 and formstarter.bat install )
where python >nul 2>nul && ( echo   ok     python for the agents kit ) || ( echo   warn   python, the agents kit needs Python 3.12 or newer )
exit /b 0
:clean
if /i "%~2"=="--all" if exist src-tauri\agent\target rmdir /s /q src-tauri\agent\target
exit /b 0
