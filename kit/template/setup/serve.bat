@echo off
setlocal
cd /d "%~dp0.."
if not exist frontend\dist\index.html ( call setup\build_frontend.bat || exit /b 1 )
set "FORMSTARTER_DIST=%cd%\frontend\dist"
call setup\stack.bat ready || exit /b 1
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
node -e "require('net').createServer().on('error', () => process.exit(1)).listen(Number(process.argv[1]), '127.0.0.1', () => process.exit(0))" "%FORMSTARTER_PORT%" 2>nul || goto :taken
for /f %%i in ('node -p "require('crypto').randomBytes(24).toString('hex')"') do set "FORMSTARTER_WINDOW_CLAIM=%%i"
echo [formstarter] open the window at http://127.0.0.1:%FORMSTARTER_PORT%/#claim=%FORMSTARTER_WINDOW_CLAIM% (once; it keeps its key on reload)
call setup\stack.bat serve
exit /b %ERRORLEVEL%
:taken
echo [formstarter] error: port %FORMSTARTER_PORT%, the engine's, is taken by another program or is not a port number. Stop that program, or set FORMSTARTER_PORT to a free port.
exit /b 1
