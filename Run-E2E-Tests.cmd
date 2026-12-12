@echo off
setlocal
pushd "%~dp0e2e" || exit /b 1
if not exist node_modules\.bin\playwright.cmd (
    call npm.cmd ci --no-audit --no-fund
    if errorlevel 1 exit /b 1
)
call npm.cmd test -- %*
set "result=%errorlevel%"
popd
exit /b %result%
