@echo off
setlocal
cd /d "%~dp0.."
call setup\stack.bat tools || exit /b 1
pushd engine
go mod download || ( popd & exit /b 1 )
popd
call setup\stack.bat ready || exit /b 1
echo [formstarter] engine compiled: engine\bin\formstarter-engine.exe
exit /b 0
