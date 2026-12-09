@echo off
title AI Video Grader - Debug mode
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python is not installed.
  echo Download it from https://www.python.org/downloads/
  echo IMPORTANT: tick "Add Python to PATH" during install, then run this file again.
  pause
  exit /b
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [ERROR] FFmpeg is not installed. Installing it now...
  winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
  echo.
  echo FFmpeg installed. Please CLOSE this window and double-click start.bat again.
  pause
  exit /b
)

echo Checking required packages (first time may take a few minutes)...
python -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Could not install packages. See the message above.
  pause
  exit /b
)

echo Starting app... your browser will open automatically.
echo To stop the app, close this window.
python app.py
echo.
echo The app stopped. If you see an error above, copy it and send it to Claude.
pause
