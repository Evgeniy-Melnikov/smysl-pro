@echo off
cd /d "%~dp0"
set "PY=runtime\python\python.exe"
if not exist "%PY%" set "PY=..\Lite\runtime\python\python.exe"
if not exist "%PY%" (
 echo See README.md
 pause
 exit /b 1
)
"%PY%" -B -X utf8 start.py
if errorlevel 1 pause
