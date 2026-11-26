@echo off
setlocal
cd /d "%~dp0..\backend"
if not exist venv\Scripts\activate.bat ( echo [formstarter] engine venv missing, run formstarter.bat install 1>&2 & exit /b 1 )
call venv\Scripts\activate.bat
if "%~1"=="" ( python formstarter_engine.py help ) else ( python formstarter_engine.py %* )
exit /b %ERRORLEVEL%
