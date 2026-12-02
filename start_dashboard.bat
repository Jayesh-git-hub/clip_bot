@echo off
setlocal
title ClipBot Studio - Local Python Fallback
cd /d "%~dp0"

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] ERROR: Python 3.11+ not found in PATH.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [*] Creating Python virtual environment in .venv ...
    python -m venv .venv
    call ".venv\Scripts\activate.bat"
    pip install --upgrade pip
    pip install -r requirements.txt
) else (
    call ".venv\Scripts\activate.bat"
)

echo [*] Starting background worker (worker.py)...
start "ClipBot Worker" cmd /k "cd /d "%~dp0" && call ".venv\Scripts\activate.bat" && python worker.py"

echo [*] Launching Streamlit UI at http://127.0.0.1:8501 ...
start "" http://127.0.0.1:8501
streamlit run app_ui.py --server.address 127.0.0.1 --server.port 8501 --server.headless false
