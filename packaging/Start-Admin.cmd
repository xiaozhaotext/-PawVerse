@echo off
setlocal
cd /d "%~dp0"
PawVerse.exe --local-admin
if errorlevel 1 pause
