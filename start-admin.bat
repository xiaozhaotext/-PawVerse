@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
python scripts\launch.py --local-admin
if errorlevel 1 (
  echo Startup failed. Existing accounts were not reset.
  pause
)
