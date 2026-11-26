@echo off
setlocal
cd /d "%~dp0"
title Resume Matcher

echo.
echo === Resume Matcher launcher ===
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10-3.13 from python.org
  echo and tick "Add python.exe to PATH" during setup. Then double-click this file again.
  pause
  exit /b 1
)

if not exist "venv\Scripts\python.exe" (
  echo [1/3] Creating a virtual environment ^(first time only^)...
  python -m venv venv
  if errorlevel 1 (
    echo Could not create the virtual environment.
    pause
    exit /b 1
  )
)

echo [2/3] Installing requirements ^(first time takes a few minutes^)...
"venv\Scripts\python.exe" -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo.
  echo Install failed. Scroll up to see the error and send it to Claude.
  pause
  exit /b 1
)

echo.
echo Choose how to run:
echo   - Paste your Ollama API key and press Enter  = cloud mode
echo   - Just press Enter                           = local Ollama on this PC
echo.
set "KEY="
set /p KEY="Ollama API key (hidden text is not supported, paste carefully): "
if defined KEY set "OLLAMA_API_KEY=%KEY%"

echo.
echo [3/3] Starting the app. Your browser will open at http://localhost:8501
echo Close this window to stop the app. If asked for an email, press Enter.
echo.
"venv\Scripts\python.exe" -m streamlit run app.py
pause
