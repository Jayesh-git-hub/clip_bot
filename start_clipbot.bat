@echo off
setlocal
title ClipBot Studio Launcher
cd /d "%~dp0"

if not exist "data" mkdir "data"
if not exist "secrets" mkdir "secrets"
if exist "data\youtube_token.json" copy /Y "data\youtube_token.json" "secrets\youtube_token.json" >nul
if exist "client_secrets.json" copy /Y "client_secrets.json" "secrets\client_secrets.json" >nul

where docker >nul 2>&1
if %errorlevel% equ 0 (
    docker info >nul 2>&1
    if %errorlevel% equ 0 (
        echo [*] Docker detected. Starting ClipBot UI and Worker via Docker Compose...
        docker compose up -d --build
        if %errorlevel% equ 0 (
            start "" http://127.0.0.1:8501
            echo [+] ClipBot running at http://127.0.0.1:8501
            exit /b 0
        )
    )
)

echo [*] Docker not running/installed; falling back to local Python environment...
call "%~dp0start_dashboard.bat"
