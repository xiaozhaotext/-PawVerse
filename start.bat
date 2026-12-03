@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo PawVerse - starting local development edition...
python scripts\launch.py
if errorlevel 1 (
  echo Startup failed. Read the error above and docs\troubleshooting.md.
  pause
)
