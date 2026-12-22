@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
setup\stack.bat python setup\agents.py %*
