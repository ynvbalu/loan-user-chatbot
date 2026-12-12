@echo off
setlocal
set "PY=%~dp0loan-user-agentic-python-service\.venv\Scripts\python.exe"
if not exist "%PY%" (
 echo Missing Python environment in loan-user-agentic-python-service\.venv
 pause
 exit /b 1
)
"%PY%" -B -u "%~dp0launch.py" %*
if errorlevel 1 (
 if "%~1"=="" pause
 exit /b 1
)
