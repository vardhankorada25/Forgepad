@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "FORGEPAD_KEY="
set "PYTHONDONTWRITEBYTECODE=1"
set "mode=interactive"
if "%~1"=="" goto local
if /i "%~1"=="--batch" (
    set "mode=batch"
    goto local
)
if /i "%~1"=="--disconnected" goto strict
echo Usage: Verify offline.cmd [--batch or --disconnected]
exit /b 1

:strict
set "mode=--disconnected"
call :check_adapter
if errorlevel 1 exit /b 2
goto run

:local
echo Local test only. This does not verify disconnected startup.
:run
python offline_test.py
if errorlevel 1 goto fail
python sdk_check.py
if errorlevel 1 goto fail
if /i "%mode%"=="--disconnected" (
    call :check_adapter
    if errorlevel 1 exit /b 2
    echo Windows reported no active network before and after testing. Cold boot remains a separate check.
)
echo Local repair, validation and restore passed.
if "%mode%"=="interactive" pause
exit /b 0

:fail
echo Check failed. See the error above.
if "%mode%"=="interactive" pause
exit /b 1

:check_adapter
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ([System.Net.NetworkInformation.NetworkInterface]::GetIsNetworkAvailable()) { exit 2 }; exit 0"
if not "%errorlevel%"=="0" (
    echo Disconnected check incomplete. Network available or adapter status unavailable.
    exit /b 2
)
exit /b 0
