@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "FORGEPAD_KEY="
echo Forgepad / Local sandbox demo
echo This runs in a disposable copy. Your projects stay unchanged.
python offline_test.py
if errorlevel 1 echo Demo failed. Check Ollama and the installed 1.5B model.
pause
