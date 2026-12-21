@echo off
cd /d "%~dp0"
python -m forgepad gui
if errorlevel 1 pause
