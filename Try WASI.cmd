@echo off
cd /d "%~dp0"
python -m forgepad --root examples/orders debug orders.py "Sum quantities for duplicate normalized SKUs. Use += instead of assignment. Preserve the imports and public API." --test wasi
pause
