@echo off
title ClipBot AI - Viral Shorts Studio
color 0b
echo =====================================================================
echo                CLIPBOT AI - VIRAL SHORTS STUDIO
echo =====================================================================
echo.
echo [*] Checking Python and dependencies...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] ERROR: Python is not found in PATH. Please install Python 3.10+
    pause
    exit /b 1
)

echo [*] Launching Streamlit Dashboard on http://localhost:8501 ...
echo [*] Press Ctrl+C anytime in this window to stop the dashboard.
echo.

cd /d "%~dp0"
start "" http://localhost:8501
streamlit run app_ui.py --server.port 8501 --server.headless false

pause
