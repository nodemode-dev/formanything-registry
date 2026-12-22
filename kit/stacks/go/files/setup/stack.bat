@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
set "ENGINE=%CD%\engine\bin\formstarter-engine.exe"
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
where go >nul 2>nul || goto :nogo
pushd engine
set "CGO_ENABLED=0"
go build -trimpath -ldflags "-s -w" -o "%ENGINE%" . 1>&2
if errorlevel 1 ( popd & echo [formstarter] error: the engine did not compile 1>&2 & exit /b 1 )
popd
exit /b 0
:nogo
if exist "%ENGINE%" exit /b 0
echo [formstarter] error: the engine is not installed: install Go 1.26 or newer from https://go.dev/dl, then run formstarter.bat install 1>&2
exit /b 1
:run
if not exist "%ENGINE%" call :compile
if not exist "%ENGINE%" exit /b 1
"%ENGINE%" %*
exit /b %ERRORLEVEL%
:python
call :compile || exit /b 1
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
if exist src-tauri\binaries\formstarter-engine-*.exe exit /b 0
exit /b 1
:tools
where go >nul 2>nul && exit /b 0
echo [formstarter] error: Go 1.26 or newer is required: https://go.dev/dl 1>&2
exit /b 1
:doctor
set "FAIL=0"
where go >nul 2>nul && ( echo   ok     go ) || ( echo   FAIL   go, Go 1.26 or newer is required: https://go.dev/dl & set "FAIL=1" )
if exist "%ENGINE%" ( echo   ok     engine program ) else ( echo   warn   engine program, run formstarter.bat install )
where python >nul 2>nul && ( echo   ok     python for the agents kit ) || ( echo   warn   python, the agents kit needs Python 3.12 or newer )
exit /b %FAIL%
:clean
for %%p in (src-tauri\binaries engine\bundle\window engine\bundle\skills) do if exist %%p rmdir /s /q %%p
if /i "%~2"=="--all" if exist engine\bin rmdir /s /q engine\bin
exit /b 0
