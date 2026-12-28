@echo off
cd /d "%~dp0"
if not defined SMYSL_WORKER exit /b 2
if not defined SMYSL_SERVER exit /b 2
set "PY=runtime\python\python.exe"
if not exist "%PY%" set "PY=..\Lite\runtime\python\python.exe"
"%PY%" -B -X utf8 worker.py
