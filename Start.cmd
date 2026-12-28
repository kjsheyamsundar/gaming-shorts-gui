@echo off
setlocal
cd /d "%~dp0"
set "APP_PY=%~dp0.venv\Scripts\pythonw.exe"
if not exist "%APP_PY%" set "APP_PY=pythonw.exe"
start "" "%APP_PY%" -B -E -s "%~dp0studio.py"
