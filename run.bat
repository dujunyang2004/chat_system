@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    set "PYTHON=python"
)

"%PYTHON%" manage.py migrate
if errorlevel 1 exit /b %errorlevel%
"%PYTHON%" manage.py runserver 127.0.0.1:8001
