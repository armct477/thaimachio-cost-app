@echo off
rem Opens the Thaimachio Cost Review page in your browser. Close this window to stop it.
cd /d "%~dp0"
title Thaimachio Cost Review
python -I "Pipeline\app.py"
if errorlevel 1 (
  echo.
  echo The review page could not start. If another copy is already running, just use the browser tab it opened:
  echo   http://127.0.0.1:8765/
  pause
)
