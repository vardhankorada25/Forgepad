# Setup
Install [Python](https://www.python.org/downloads/) 3.11 or newer with Tk, [Git](https://git-scm.com/downloads) and [Ollama](https://ollama.com/download). Start Ollama. No virtual environment or pip required. Windows users can run .\Install.ps1 from PowerShell. On Linux/macOS use sh install.sh and substitute python3 in examples. Linux Tk is often packaged as python3-tk. Scripts check prerequisites and ask before downloading missing weights. With installed weights use .\Install.ps1 -Offline or sh install.sh --offline. These modes never request a pull.

~~~powershell
ollama list
python independence.py
python -m forgepad gui
~~~
Local Ollama must be on 127.0.0.1:11434. Disable Ollama cloud features using OLLAMA_NO_CLOUD=1 in the server environment and restart the server. For strict privacy disconnect WAN and check that no local proxy forwards requests. If slow, close other applications. Do not load multiple large models. If the UI starts before Ollama, start Ollama and reopen Forgepad.

## Compatible APIs
Use literal loopback addresses, for example python -m forgepad --base http://127.0.0.1:1234/v1 models. Pass --model ID before the subcommand. The default native adapter filters cloud-tagged entries. Compatible local servers are trusted to operate offline. No cloud key is sent to loopback.

For a remote provider, check your account's spending caps and retention terms. PowerShell 7 example for a disposable terminal and a public test project only. Replace MODEL_ID with a current free variant. The command asks for approval. A remote provider can charge you.
~~~powershell
$env:FORGEPAD_KEY = Read-Host "Provider key" -MaskInput
try {
  python -m forgepad --base https://openrouter.ai/api/v1 --remote models
  python -m forgepad --root C:\code\public-demo --base https://openrouter.ai/api/v1 --remote --model MODEL_ID ask "Suggest a test"
} finally {
  Remove-Item Env:FORGEPAD_KEY
}
~~~
Remote prompts include relative file names, root AGENTS.md excerpt, attached files, task and any requested repair feedback. Prior chat is excluded. No remote fallback. Some endpoints require different fields or headers.

## Backup and restore
Close Forgepad first. Copy the entire project including Git metadata and the entire FORGEPAD_HOME directory (default ~/.forgepad) to encrypted storage. Keep each backup separate. Copy the directories back to their original paths with Forgepad closed. History is keyed to absolute project path. Verify with history and map. Install the same model tag and confirm its digest separately. API keys are never part of the required backup. A backup can contain secrets in file snapshots. Never publish it.

