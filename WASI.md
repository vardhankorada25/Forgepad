# Forgepad 0.6 â€¢ Python debugging in WebAssembly

Double-click **Try WASI.cmd** with local Ollama running. The example reads order items across two modules. Approve the test snapshot, watch the failing assertion, then inspect the patch. Type yes at the separate save prompt only to change the example. In Start.cmd, open examples/orders, select orders.py, switch the dropdown from cases to wasi and click Sandbox debug. Describe the intended behavior, including that normalized duplicate SKUs should have their quantities summed.

## CLI
From the extracted Forgepad folder use Python 3.11+ on Windows x64. Experimental engine pins are also available for Linux with glibc (x86-64 or AArch64) and macOS (Intel or Apple Silicon). Run python fetch_runtimes.py separately on each host. A wheel for a different platform fails verification. See RESULTS.md for validation status. The first command requires no model. The debug command needs a running provider only if the original fails.

~~~powershell
python -m forgepad --root examples/orders wasi-test
python -m forgepad --root examples/orders debug orders.py "Accumulate duplicate quantities using +=" --test wasi
python -m forgepad --root examples/orders undo orders.py
python -m forgepad --root C:\code\trusted --timeout 60 debug package/helpers.py "Fix the regression" --test wasi --symbol partition
~~~

Put standard unittest files named test*.py in tests/ under the project root. The guest imports modules from /app and /app/src. Use absolute imports. The working directory is not a writable project directory. Keep test data under /app and locate it from __file__. Never put secrets in the snapshot. Use .forgepadignore to exclude private files. Avoid running against your home directory.

## Python API

~~~python
from forgepad import Client

def approve(root, checks):
    print(root, "read-only snapshot, maximum checks", checks)
    return input("Allow WASI tests? ") == "yes"

with Client("examples/orders") as c:
    patch = c.debug("orders.py", "Sum duplicate SKU quantities using +=",
                    profile="wasi", approve_wasi=approve, attempts=2,
                    timeout=60, on_check=lambda result: print(result or "Passed"))
    if patch:
        print(patch.patch)
        # No changes are saved here. See SDK.md for reviewed apply and undo.
~~~

For large source files pass symbol="function_name" to debug. One undecorated top-level function up to 6000 characters is shown to the model along with task and diagnostic text. The enclosing module is reconstructed and tested in the guest. The rest of the file remains unchanged. The selection must have a unique name and retain its arguments. The desktop asks for a function when needed. A failed proposal may trigger a task-derived guard retry.

## Isolation and limitations

- Automatic WASI debugging runs only the guest CPython interpreter inside Wasmtime. Each check starts a separate isolated Python worker with fixed host code, a fresh Wasm store and no inherited stdin or application environment. The worker itself is trusted native code. Only the guest is capability restricted. This is an application sandbox, with no OS VM guarantee.
- The guest sees read-only /lib and /app. Network and process creation are unavailable. No host project mount, native wheels, shell commands, package installation, pytest, browser, databases or writable scratch space. Pure Python dependencies must be present in the filtered project. Tests depending on unsupported OS features can fail even when the code is correct.
- The source snapshot includes filtered UTF-8 .py, .txt, .json, .csv and .toml files up to 100 KB per file and 8 MB total, subject to the 3000-file discovery cap. Test files under tests/ cannot be selected for repair. A changed snapshot during validation aborts the run. Avoid concurrent edits and recheck after any change.
- Each check has 128 MiB guest linear memory, 30 billion fuel units and a worker timeout of 60 seconds by default. These limits exclude host setup and model inference. Host RAM usage can exceed the guest limit. Cancellation terminates the worker. The project snapshot and native runtime are unpacked to a random temp folder and removed at the end. A crash can leave plaintext temporary files. Use a private temp directory.
- Guest stdout is discarded. The last 8 KiB of stderr are retained. A failed test can contribute up to 1200 characters of diagnostic data to a repair prompt and CLI logs. Local inference is the default. Remote inference can disclose diagnostics and source. Keep remote access disabled for private work.
- Missing runtime, integrity errors, timeout, traps, zero active tests and a drop in active test count stop validation. No fallback to host execution. Guest code can misreport results or overfit tests. Review every patch. The manual check command and custom SDK callbacks remain outside this sandbox.

## Runtime provenance

Run python fetch_runtimes.py from source to obtain two unmodified archives under runtime-wasi, renamed for lookup. The wheel alone needs FORGEPAD_WASI set in the launching process to the absolute path of this folder. Both archives are SHA-256 checked against forgepad/wasi.py before use. No automatic download or global installation.

- rt.whl is the [Wasmtime Python 51.0.0 Windows x64 wheel](https://pypi.org/project/wasmtime/51.0.0/). Its Apache-2.0 WITH LLVM-exception notice is in the wheel's dist-info/licenses folder. See [Wasmtime isolation](https://docs.wasmtime.dev/security.html).
- py.zip is [CPython 3.15.3 built for WASI SDK 33](https://github.com/brettcannon/cpython-wasi-build/releases/tag/v3.15.3). See LICENSE in the archive. The guest standard library is repacked locally for startup. These components have separate licenses from Forgepad.

## Repeating the public benchmark

The public repository omits third-party Python archives. To reproduce the regression benchmark, download the versions listed in regressions.py from PyPI. For each version V, copy more_itertools/recipes.py and more_itertools/more.py from the release into ../fixtures/moreV/ alongside its license. For upstream_check.py, also put the more_itertools package for 8.0.2 and 8.1.0 under ../fixtures/upstreamV/ along with tests/test_recipes.py from 8.1.0 under ../fixtures/upstream8.1.0/tests/. The local Forgepad-0.4-fixtures.zip also provides selected [more-itertools](https://pypi.org/project/more-itertools/) files with upstream licenses. Read [the release history](https://github.com/more-itertools/more-itertools/blob/master/docs/versions.rst) for the original changes. With the two Qwen2.5-Coder tags installed locally, run from Forgepad.

~~~powershell
python upstream_check.py ..\fixtures
python regressions.py ..\fixtures 2
$env:FORGEPAD_LIVE_WASI = '1'
python -m unittest discover -s tests
~~~

The first script checks the upstream recipes suite with a guided fix. The second compares individual functions and independent assertions with up to two proposals per model. Both scripts use disposable copies and approve sandbox checks only. Neither accepts a source save. These are separate experiments. See RESULTS.md for results.


See [script profiles](SCRIPTS.md) and [test results](RESULTS.md).
