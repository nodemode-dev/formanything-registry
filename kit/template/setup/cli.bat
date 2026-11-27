@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0..\backend"
if not exist venv\Scripts\python.exe ( echo [formstarter] engine venv missing, run formstarter.bat install 1>&2 & exit /b 1 )
"venv\Scripts\python.exe" formstarter_engine.py cli %*
exit /b %ERRORLEVEL%
