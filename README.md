# Forgepad
**0.10.25 preview** | [Python SDK](SDK.md) | [Script debugging](SCRIPTS.md) | [Python WASI](WASI.md) | [Security](SECURITY.md) | [Test results](RESULTS.md)

Forgepad proposes patches, checks them in a disposable sandbox and waits for you to review the diff before saving. Use local Ollama or explicitly authorize a compatible third-party API.

## Progress toward v1.0

`##########----------` **2/4 repairs passed withheld checks on replay (50%)** with local Qwen2.5-Coder 1.5B. On the fresh comparison the previous build passed 2/4 and an experimental third attempt passed 1/4. We kept the original third attempt and made structured editing available on attempt four. The earlier 2/6 came from different projects. [Comparison and limitations](RESULTS.md).

`#############-------` **7 of 11 original month-one checklist groups complete (64%)**

`################----` **9 of 11 local-only groups complete (82%)**

The local checklist uses live Ollama capability checks and local generation limits in place of external provider and quota checks. It excludes pricing and billing. Expanded retrieval, session recovery and the previous Windows vault and Linux CI runs complete the local validation group. Each group has equal weight. Clean-machine installation with disconnected startup and final offline acceptance with a release freeze remain open.

**0.10.23 preview** changes macOS script worker shutdown and adds five extra rounds of the affected tests on macOS. A native crash still stops validation. [Four additional release pairs](RESULTS.md) exercise the local Python repair loop.

`#####---------------` **1/4 repairs passed withheld checks** with Qwen2.5-Coder 1.5B compared with 1/4 on 0.10.22. A separate three-attempt comparison tied at 1/2 on two more projects. These are focused function checks on filtered project snapshots.

**0.10.22 preview** can recover omitted type annotations on a local Python retry. [Four new release pairs](RESULTS.md) test automatic debugging with complete target files and 99 to 175 modules per snapshot.

`##########----------` **2/4 repairs passed withheld tests on replay** using Qwen2.5-Coder 1.5B. The previous preview passed 3/4 on the same cases. These are focused function checks inside WASI. The release checklist remains unchanged.

**0.10.21 preview** adds [automatic Python debugging and clean wheel verification](SDK.md). Forgepad can trace failing tests across files, ask you to confirm the highest-ranked function, and validate a proposed edit in WASI. Saving requires a separate review.

**0.10.20 local repair evaluation** with Qwen2.5-Coder on three projects new to this benchmark

`#############-------` **2/3** with 1.5B on both 0.10.19 and 0.10.20

`--------------------` **0/3** with 0.5B on both versions

`#######-------------` **1/3** starting with 0.5B and allowing a 1.5B retry on 0.10.20

Azure CLI Core and BigQuery passed with 1.5B. SQLAlchemy remains unsolved. The new opt-in [failing test context](SDK.md) showed no gain at 1.5B. [Results and limitations](RESULTS.md) cover the discarded prototype, the frozen comparison and the additional larger-model retry. Each task supplies the function and expected behavior.

**0.10.19 local repair evaluation** with Qwen2.5-Coder 0.5B

`####################` **1/1** on the known mypy case with explicit permission to widen the return type

`--------------------` **0/3** on Distributed, Dagster and Lightning before tuning

`--------------------` **0/1** on Celery after the first three changes, before generator tuning

`####################` **4/4** on those same cases after targeted changes

[The results](RESULTS.md) separate first attempts from retests. Each task supplies the target and a behavior description. The model selects among constrained choices and Forgepad constructs the edits. These retests measure regression coverage.

**0.10.18 local repair evaluation** with Qwen2.5-Coder 0.5B

`--------------------` **0/2** on NLTK and mypy with the previous SDK

`##########----------` **1/2** after tuning. NLTK passed and mypy remained unresolved.

`--------------------` **0/2** on Dask and Keras before seeing their repair results

`####################` **2/2** on the same Dask and Keras cases after additional tuning

[The benchmark](RESULTS.md) supplies a file, function and task. Each score covers just two cases. These checks do not close either offline release milestone.

**0.10.17 local repair evaluation** with Qwen2.5-Coder 0.5B

`--------------------` **0/2** on Ansible and IPython with the previous SDK

`####################` **2/2** on those same cases after tuning

`####################` **1/1** on Moto, selected after tuning with no further SDK changes

The file, function and desired behavior were supplied. [See the test design and limits](RESULTS.md).

**0.10.16 local repair evaluation** with Qwen2.5-Coder 0.5B

`--------------------` **0/3** on the first Robot Framework, Jedi and Pipenv attempts

`####################` **3/3** on the same tasks after tuning

`####################` **1/1** on Poetry, selected after tuning with no further SDK edits

These are separate samples. The Poetry result is a single success on a related bug category. [See release pairs, controls and limits](RESULTS.md).

**0.10.15 local repair evaluation** on NetworkX and FontTools

`--------------------` **0/2** with Qwen2.5-Coder 0.5B before tuning on these projects

`##########----------` **1/2** with Qwen2.5-Coder 1.5B on the same frozen SDK

`####################` **2/2** with 0.5B after adding targeted guards

The earlier openpyxl and Docutils development cases improved from 0/2 to 2/2. Across the four older package snapshots, Forgepad staged 854 Python files. Each task supplied a file and function. [See the frozen baseline, test setup and limitations](RESULTS.md).

**0.10.14 multi-module repairs** with local Qwen2.5-Coder 0.5B

`--------------------` **0/2 before** on historical Click and Packaging regressions

`####################` **2/2 after** on separate checks in Python WASI

The two fixtures stage 29 modules across both older packages. Forgepad received the target function and issue description. These cases guided development. [See fixture changes, limits and replay commands](RESULTS.md).

**0.10.13 sandboxed Python repairs** on historical Django, Babel and Black regressions

`--------------------` **0/3 before** with Qwen2.5-Coder 0.5B

`####################` **3/3 after** with constrained local choices and separate validation tests

Forgepad edited copies of complete modules ranging from 20,591 to 42,619 bytes. Only the selected functions ran in WASI. These three cases informed development. [Read the test design and limitations](RESULTS.md).

**0.10.12 Python method lookup** on Django, Sphinx and SymPy

`####################` **18/18 exact file and line** (previously 2/18)

`####################` **9/9 correct parameter names with exact source** using local Qwen2.5-Coder 0.5B (previously 0/9)

These targeted questions measure lookup and signature reading. [Repair tests and limitations](RESULTS.md) are reported separately.

**Earlier general retrieval checks**

`##################--` **21/24 queries found the target file in the top three**  
`##############------` **17/24 returned the expected definition first**

See [measured results](RESULTS.md) for the repair breakdown and reproduction steps.

## Check offline dependencies

Run `python -m forgepad offline-status` to check the default model and Python WASI files. Select another profile with `--profile cases`, `js`, `lua`, `ts` or `rb`. For example:

```sh
python -m forgepad --model qwen2.5-coder:0.5b offline-status --profile js
```

Exit code 0 means local Ollama lists the model and the required files match their pinned hashes. Exit code 1 means a prerequisite is missing or unreadable. The command does not create project history, generate code, download files or change connectivity. Run the functional check below to test inference. Physical offline startup still requires a disconnected machine.

## Detect failing JavaScript, TypeScript, Ruby and Lua modules

Run `python -m forgepad --root ./my-project detect --profile scripts` to discover paired tests. Use `js`, `ts`, `rb` or `lua` instead of `scripts` to scan one language. Each pair runs in a separate WebAssembly guest after one confirmation for the displayed number of suites. No model is used. See [script tests](SCRIPTS.md) for the test format.

Name a test after its module, for example `src/price.js` and `src/price.test.js`. The generic `forgepad.test.js` also works in a folder with one JavaScript source. The scanner reports failing modules and case numbers, plus incomplete runs. When a failed check directly calls a recognized function, it also shows the candidate name, declaration line and test line. It cannot infer missing tests or follow imports between script modules. See [the real release comparisons](RESULTS.md) for measured coverage.

## Detect failures across Python files

Run `python -m forgepad --root ./my-project detect` with the [Python WASI runtime](WASI.md) and unittest files under `tests/`. Approve one sandbox run. No target name, model or API key is required. A failing suite returns exit code 1 and shows likely functions with their definition lines and counts of failing and passing tests that called them. Passing tests return 0.

The scan favors the innermost project traceback frame, then functions called by more failing and fewer passing tests. Ties favor earlier calls. Review the evidence before requesting a repair. Code that tests never execute, import failures, decorated functions and setup failures can be missed. A failing test can itself be wrong. Only scan trusted projects. Guest code can influence the evidence.

Run `python detection_check.py` for three pinned package examples. Add `--repair` for a separate local model check against hidden assertions. Use `--cache DIRECTORY` with packaging-24.2.whl, tomli-2.2.1.whl and pyhumps-3.8.0.whl to avoid downloading the fixtures.

## Multi-file debugging

Run `python multi_check.py --controls-only` with Python WASI to exercise the original and deliberately broken packages. Run `python multi_check.py` to add local model repairs. Use `--cache DIRECTORY` with toolz-1.0.0.whl, boltons-24.0.0.whl and pytimeparse-1.1.8.whl for an offline run. Without a cache the script fetches pinned wheels from PyPI before restricting Python connections to loopback Ollama.

The benchmark loads filtered package snapshots with multiple Python modules. A task specifies one target file and one function. Forgepad tests a proposed change through the package API and checks that every fixture file remains unchanged. See [the results](RESULTS.md) for coverage limits.

Local Python debugging can narrow an assertion failure to a small set of line edits for casing, window sizes and range bounds. Explicit adjacent group sizes, unambiguous padding and delimiter retries use rules. Candidates must pass the chosen checks before review. A passing example does not guarantee correctness on other inputs.

## Measure local repairs

To compare both installed models on the same six packages, run:

```sh
python fresh_check.py --model qwen2.5-coder:1.5b --model qwen2.5-coder:0.5b
```

This downloads six pinned wheels for extraction only. Pass `--cache DIRECTORY` with `name-version.whl` files to avoid downloads. Use `--controls-only` to validate the original and broken functions without inference. Every control runs before scoring. A failed repair returns a nonzero status after both models finish.

Run `python holdout_check.py --controls-only` with the [Python WASI runtime](WASI.md) to check five pinned Python package fixtures. Omit `--controls-only` to run local Qwen2.5-Coder 1.5B with two attempts per case. Use `--model qwen2.5-coder:0.5b` for the smaller model. See [the benchmark and its limitations](RESULTS.md).

For a startup and rollback check without disconnecting your computer, run `python offline_test.py` with Ollama already running and the default model installed. The test restricts Python socket events to the local model endpoint before importing Forgepad. It verifies saved content, closes and reopens the project, checks the undo record and restores the original file. The socket hook covers the Python process. The Ollama service and OS remain online.

On Windows, run `& '.\Verify offline.cmd' --batch` in PowerShell for both CLI and SDK checks without a pause. The default double-click mode pauses at the end. Both allow the computer to remain online. The optional `--disconnected` mode checks Windows network availability before and after the tests and returns 2 if an active network is reported or the check is unavailable. Test failures return 1. A successful run returns 0. The script never changes network settings. Two observations cannot establish continuous isolation or prove that the system started offline.

## What happens during review

The CLI and Python SDK check the inputs again after you approve a debug proposal. If a test or another file in the checked snapshot changed, start a new debug run. The original source remains in place. Approval is still required for each write.

To reproduce the historical regression controls with the [Python WASI runtime](WASI.md), run `python historical_check.py --controls-only`. Omit the flag to try local repairs with Qwen2.5-Coder 1.5B. The script downloads eight pinned wheels and extracts selected functions without installing packages. See [measured results and limitations](RESULTS.md).

## Repair a single arithmetic operator

For Python, select an undecorated top-level function with a single arithmetic expression. In a trusted checkout containing a unittest suite, adapt the file and function name to your code.

~~~powershell
python -m forgepad --root . debug utils.py "Fix the arithmetic operator. Find the difference between dates." --test wasi --symbol within_delta
~~~

For a simple JavaScript or TypeScript line, include "arithmetic operator" in the task and select one line. With native Ollama, Forgepad asks for a replacement operator and checks the resulting code in the script guest. For example, with a trusted index.js and forgepad.test.js in the project:

~~~powershell
python -m forgepad --root . debug index.js "Fix the arithmetic operator. Return the product." --test js --symbol L3-3
~~~

See the [SDK example](SDK.md#arithmetic-repair-with-local-ollama) and [six npm repair cases](RESULTS.md).

## Find code by describing it

From the source checkout, try these commands with a trusted Python project. The first prints the best matching identifier and its source line without using AI. The second asks local Ollama about one matching definition. Check the printed location before relying on the answer.

~~~powershell
python -m forgepad --root . locate "choose comparison"
python -m forgepad --root . ask-project "How does choose comparison limit prompt length?"
~~~

See the [SDK guide](SDK.md) for scope and the [test results](RESULTS.md) for six Python projects including Pyflakes and cssselect.

## Changes in 0.7

The local model can choose a single comparison edit in a JavaScript or TypeScript line, or in a Python function when asked to fix a comparison. Each proposal still runs through the selected validator and diff review. See [measured results](RESULTS.md) for the three new script examples, upstream Python tests and remaining limits.

## Quick start

Use Python 3.11+ with Tk and a running Ollama server. The default model is qwen2.5-coder:1.5b. See [setup](SETUP.md) for model installation and API options.

~~~powershell
python -m forgepad models
python -m forgepad gui
~~~

For WebAssembly on Windows x64 or experimental Linux and macOS hosts, run the optional download once from the source directory. It verifies hashes and writes only under runtime-wasi. GitHub source excludes model weights and runtime binaries.

~~~powershell
python fetch_runtimes.py
python -m forgepad --root examples/last script-test array-last.ts
python -m forgepad --root examples/multiple script-test multiple.rb
~~~

Python supports pure unittest projects. JavaScript, TypeScript, Ruby and Lua support single source modules with a matching test script. TypeScript runs without static type checking. Guest checks need no provider. Repairs need a model.

A local-first coding assistant for small projects. MIT licensed, single-user, early preview. No subscription, OpenAI account or pip packages required. Model weights have separate licenses.

**On Windows** start Ollama, double-click Start.cmd and choose Open folder. Pick a small text file and type a task. Ask explains the selected file. Propose edit opens a diff that you can apply or reject. Ctrl+Enter asks, Ctrl+S reviews manual edits. Detach clears the file context. Undo previews the latest snapshot. Use the CLI for new files, multiple files, approved tests and third-party APIs.

**Try sandbox.cmd** runs an automatic local repair on a disposable calculator example. To review a fix yourself, open examples/calculator, select calculator.py, ask to fix both functions and click **Sandbox debug**. The built-in cases interpreter supports small integer functions. For multi-file Python unittest projects, select wasi or open Try WASI.cmd. The optional offline runtime supports Windows x64. See WASI.md for the example, SDK and limits. Docker remains experimental.

## From this directory in PowerShell
~~~powershell
python -m forgepad models
python -m forgepad --root C:\code\demo gui
python -m forgepad --root C:\code\demo map
python -m forgepad --root examples/calculator debug calculator.py "Fix add and multiply"
python -m forgepad --root C:\code\demo ask "Explain the entry point" --file app.py
python -m forgepad --root C:\code\demo edit mathlib.py "Implement square(x)"
python -m forgepad --root C:\code\demo batch "Rename LIMIT to MAX_ITEMS" config.py app.py
python -m forgepad --root C:\code\demo undo mathlib.py
python -m forgepad --root C:\code\demo history
~~~
Use --ref other.py after an ask or edit task for extra context. Use --attempts 1 before --test to disable repair retries. Each batch file is approved separately and earlier saves remain if interrupted. Type yes only after inspection. Ctrl+C interrupts the CLI. Debugging tests proposals before approval.

**Trust boundary** Only open trusted projects. The separate manual check command runs on the host with your permissions and network access. Never run generated commands without reading them. History and file snapshots live in plaintext outside the project. Avoid secrets. Always keep independent backups.

[Contributing](CONTRIBUTING.md) Ãƒâ€šÃ‚Â· [License](LICENSE)
