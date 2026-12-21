@echo off
setlocal
cd /d "%~dp0"
set "FORGEPAD_KEY="
set "PYTHONDONTWRITEBYTECODE=1"
echo This check never changes any network settings.
echo Start Ollama and disconnect from the internet first for a physical offline check.
powershell -NoProfile -Command "Write-Host 'Windows reports an active network adapter:' ([System.Net.NetworkInformation.NetworkInterface]::GetIsNetworkAvailable())"
python offline_test.py
if errorlevel 1 goto fail
python sdk_check.py
if errorlevel 1 goto fail
echo Local repair, validation and restore passed.
goto end
:fail
echo Check failed. See the error above.
:end
pause
