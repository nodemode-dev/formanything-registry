@echo off
setlocal
cd /d "%~dp0.."
call setup\stack.bat ready || exit /b 1
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
if "%FORMSTARTER_PORT%"=="6280" goto :clash
if "%FORMSTARTER_PORT%"=="6281" goto :clash
node -e "require('net').createServer().on('error', () => process.exit(1)).listen(Number(process.argv[1]), '127.0.0.1', () => process.exit(0))" "%FORMSTARTER_PORT%" 2>nul || goto :taken
call setup\stack.bat serve "%~1"
exit /b %ERRORLEVEL%
:clash
echo [formstarter] error: FORMSTARTER_PORT is %FORMSTARTER_PORT%, a port the window takes: 6280 for the window, 6281 for its preview. Unset FORMSTARTER_PORT to use 8280, or set it to another free port.
exit /b 1
:taken
echo [formstarter] error: port %FORMSTARTER_PORT%, the engine's, is taken by another program or is not a port number. Stop that program, or set FORMSTARTER_PORT to a free port.
exit /b 1
