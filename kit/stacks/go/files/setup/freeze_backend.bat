@echo off
setlocal
cd /d "%~dp0.."
call setup\stack.bat tools || exit /b 1
if not defined FORMSTARTER_ENGINE_TARGET for /f "tokens=2" %%t in ('rustc -vV ^| findstr /b /c:"host: "') do set "FORMSTARTER_ENGINE_TARGET=%%t"
if not defined FORMSTARTER_ENGINE_TARGET ( echo [formstarter] error: Rust says which computer the app is built for, get it from https://rustup.rs 1>&2 & exit /b 1 )
set "GOARCH=amd64"
if /i "%FORMSTARTER_ENGINE_TARGET:~0,8%"=="aarch64-" set "GOARCH=arm64"
if not exist frontend\dist\index.html ( call setup\build_frontend.bat || exit /b 1 )
call :unpack
xcopy /e /i /y /q frontend\dist engine\bundle\window >nul || exit /b 1
del /s /q engine\bundle\window\*.map >nul 2>nul
xcopy /e /i /y /q skills engine\bundle\skills >nul || exit /b 1
if not exist src-tauri\binaries mkdir src-tauri\binaries
set "OUT=%CD%\src-tauri\binaries\formstarter-engine-%FORMSTARTER_ENGINE_TARGET%.exe"
set "CGO_ENABLED=0"
set "GOOS=windows"
pushd engine
go build -trimpath -ldflags "-s -w" -o "%OUT%" .
set "CODE=%ERRORLEVEL%"
popd
call :unpack
if not "%CODE%"=="0" ( echo [formstarter] error: the engine did not compile 1>&2 & exit /b 1 )
"%OUT%" --selfcheck || exit /b 1
echo [formstarter] engine program ready: %OUT%
exit /b 0
:unpack
for %%p in (engine\bundle\window engine\bundle\skills) do if exist %%p rmdir /s /q %%p
exit /b 0
