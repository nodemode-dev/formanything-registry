@echo off
setlocal
cd /d "%~dp0.."
if not exist frontend\dist\index.html ( call setup\build_frontend.bat || exit /b 1 )
set "FORMSTARTER_DIST=%cd%\frontend\dist"
cd backend
if not exist venv\Scripts\activate.bat ( echo [formstarter] engine venv missing, run formstarter.bat install & exit /b 1 )
call venv\Scripts\activate.bat
if not defined FORMSTARTER_PORT set "FORMSTARTER_PORT=8280"
python -c "import socket; socket.socket().bind(('127.0.0.1', int('%FORMSTARTER_PORT%')))" 2>nul || goto :taken
echo [formstarter] serving http://127.0.0.1:%FORMSTARTER_PORT%
python -m uvicorn app.main:app --host 127.0.0.1 --port %FORMSTARTER_PORT%
exit /b %ERRORLEVEL%
:taken
echo [formstarter] error: port %FORMSTARTER_PORT%, the engine's, is taken by another program or is not a port number. Stop that program, or set FORMSTARTER_PORT to a free port.
exit /b 1
