@echo off
setlocal
if not defined FORMSTARTER_CALLER_DIR set "FORMSTARTER_CALLER_DIR=%CD%"
cd /d "%~dp0"
set "CMD=%~1"
set "ARG=%~2"
if "%CMD%"=="" set "CMD=boot"
if /i "%CMD%"=="boot" ( call setup\boot_all.bat & goto :done )
if /i "%CMD%"=="dev" ( call setup\boot_all.bat & goto :done )
if /i "%CMD%"=="install" ( call setup\install_all.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="install-desktop" ( call setup\install_desktop.bat & goto :done )
if /i "%CMD%"=="backend" ( call setup\boot_backend.bat & goto :done )
if /i "%CMD%"=="frontend" ( call setup\boot_frontend.bat & goto :done )
if /i "%CMD%"=="build" ( call setup\build_frontend.bat & goto :done )
if /i "%CMD%"=="serve" ( call setup\serve.bat & goto :done )
if /i "%CMD%"=="freeze" ( call setup\freeze_backend.bat & goto :done )
if /i "%CMD%"=="desktop" (
  if /i "%ARG%"=="build" ( call setup\desktop_build.bat %3 %4 %5 %6 %7 %8 %9 ) else ( call setup\desktop_dev.bat %3 %4 %5 %6 %7 %8 %9 )
  goto :done
)
if /i "%CMD%"=="doctor" ( call setup\doctor.bat & goto :done )
if /i "%CMD%"=="mcp" ( call setup\mcp.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="cli" ( call setup\cli.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="agents" ( call setup\agents.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="claude" ( call setup\claude.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="codex" ( call setup\codex.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="cursor" ( call setup\cursor.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="antigravity" ( call setup\antigravity.bat %2 %3 %4 %5 %6 %7 %8 %9 & goto :done )
if /i "%CMD%"=="clean" ( call setup\clean.bat %ARG% & goto :done )
if /i "%CMD%"=="version" ( call :version & goto :done )
if /i "%CMD%"=="--version" ( call :version & goto :done )
if /i "%CMD%"=="help" ( call :usage & exit /b 0 )
echo [formstarter] unknown command: %CMD%
call :usage
exit /b 2
:done
exit /b %ERRORLEVEL%
:version
for /f "tokens=2 delims='" %%v in ('findstr /b /c:"export const VERSION" frontend\src\version.ts') do echo FormStarter %%v
exit /b 0
:usage
echo formstarter.bat [command]
echo   boot ^| install [--lite] ^| install-desktop ^| backend ^| frontend ^| build ^| serve ^| freeze
echo   desktop dev ^| desktop build [--config file] ^| doctor ^| mcp ^| cli [command] ^| agents sync^|check^|status^|install [--dry-run] ^| claude^|codex^|cursor^|antigravity [--print-config] ^| clean [--all] ^| version ^| help
exit /b 0
