@echo off
setlocal EnableExtensions DisableDelayedExpansion
if not defined FORMSTARTER_CALLER_DIR set "FORMSTARTER_CALLER_DIR=%CD%"
cd /d "%~dp0.."
setup\stack.bat python setup\agent_launch.py antigravity %*
