@echo off
setlocal
cd /d "%~dp0.."
if not exist backend\venv\Scripts\activate.bat ( echo [formstarter] error: engine venv missing, run formstarter.bat install 1>&2 & exit /b 1 )
call backend\venv\Scripts\activate.bat
python setup\agent_launch.py antigravity %*
exit /b %ERRORLEVEL%
