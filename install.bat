@echo off
title AI Video Grader - Install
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
  echo FFmpeg is not installed. Installing it now...
  winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
  echo.
  echo FFmpeg installed. Please CLOSE this window and double-click install.bat again.
  pause
  exit /b
)

echo Installing packages (first time may take a few minutes)...
python -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Could not install packages. See the message above.
  pause
  exit /b
)

python make_shortcut.py
if errorlevel 1 (
  echo [ERROR] Could not create the Desktop icon.
  pause
  exit /b
)

echo.
echo ==================================================
echo  DONE! Open "AI Video Grader" from your Desktop.
echo ==================================================
pause
