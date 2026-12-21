@echo off
cd /d "%~dp0"
python -m forgepad --root examples/duration script-test ms.js
if errorlevel 1 goto done
python -m forgepad --root examples/numeric script-test index.js
if errorlevel 1 goto done
python -m forgepad --root examples/serialize script-test json.lua
if errorlevel 1 goto done
python -m forgepad --root examples/last script-test array-last.ts
if errorlevel 1 goto done
python -m forgepad --root examples/multiple script-test multiple.rb
:done
pause
