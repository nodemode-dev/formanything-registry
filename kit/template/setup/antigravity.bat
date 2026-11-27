@echo off
setlocal EnableExtensions DisableDelayedExpansion
if not defined FORMSTARTER_CALLER_DIR set "FORMSTARTER_CALLER_DIR=%CD%"
cd /d "%~dp0.."
if not exist backend\venv\Scripts\python.exe ( echo [formstarter] error: engine venv missing, run formstarter.bat install 1>&2 & exit /b 1 )
"backend\venv\Scripts\python.exe" setup\agent_launch.py antigravity %*
exit /b %ERRORLEVEL%
