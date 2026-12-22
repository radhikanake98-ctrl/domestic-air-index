@echo off
cd /d "C:\Users\hp\domestic-air-index\backend"

if exist "..\venv\Scripts\python.exe" (
    set "PY=..\venv\Scripts\python.exe"
) else (
    set "PY=python"
)

"%PY%" -m uvicorn --version >nul 2>&1
if errorlevel 1 (
    echo Installing missing packages...
    "%PY%" -m pip install fastapi uvicorn numpy requests
)

echo Starting Domestic Air Index server...
"%PY%" -m uvicorn main:app --reload
pause
