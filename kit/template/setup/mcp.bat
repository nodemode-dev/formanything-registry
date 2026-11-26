@echo off
setlocal
cd /d "%~dp0..\backend"
if not exist venv\Scripts\activate.bat ( echo [formstarter] engine venv missing, run formstarter.bat install 1>&2 & exit /b 1 )
call venv\Scripts\activate.bat
python formstarter_engine.py mcp %*
exit /b %ERRORLEVEL%
