@echo off
setlocal
cd /d "%~dp0.."
where cargo >nul 2>nul || ( echo [formstarter] no engine to install: it is in the window. The MCP server and the command line from source need Rust 1.82 or newer: https://rustup.rs & exit /b 0 )
call setup\stack.bat ready || exit /b 1
echo [formstarter] agent program compiled: the MCP server and the command line are ready
exit /b 0
