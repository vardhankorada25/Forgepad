param([switch]$Offline)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
Get-Command python,ollama,git | Select-Object Name,Source
python -c "import sys,tkinter,sqlite3; assert sys.version_info >= (3,11)"
if ($LASTEXITCODE) { throw "Install Python 3.11+ with Tk and SQLite" }
ollama show qwen2.5-coder:1.5b
if ($LASTEXITCODE) {
    if ($Offline) { throw "Start Ollama with qwen2.5-coder:1.5b already installed" }
    if ((Read-Host "Download qwen2.5-coder:1.5b (986 MB)? Type yes") -ne "yes") { throw "Cancelled" }
    ollama pull qwen2.5-coder:1.5b
    if ($LASTEXITCODE) { throw "Start Ollama and retry" }
}
python independence.py
if ($LASTEXITCODE) { throw "Local model check failed" }
