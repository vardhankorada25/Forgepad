# Forgepad 0.6 · JavaScript, TypeScript, Ruby and Lua

Open **Try scripts.cmd** to run five upstream modules locally. Each suite asks for confirmation and uses the optional WebAssembly runtime described in WASI.md. No model or package manager is needed for this check. To watch the repair experiment, run **python script_check.py** in the extracted Forgepad directory with Ollama running. That trusted benchmark creates temporary copies and automatically approves only matching restores and undo inside those copies.

Run **python fetch_runtimes.py** once before using these profiles. TypeScript 5.8.3 transpiles the source to CommonJS inside QuickJS. Write JavaScript assertions in forgepad.test.ts against subject exports. Type imports are erased. Runtime dependencies and type checking are unsupported. Ruby 3.3 uses the minimal ruby.wasm 2.10.1 interpreter. Define methods or classes and call them directly in forgepad.test.rb. Gems are unavailable. See examples/last and examples/multiple for ts-extras and Rails Active Support sources, licenses and tests.

Explicit index or remainder instructions can trigger a one-line rule retry. Every retry must pass guest checks. The SDK exposes repair_method.

## Detect failing JavaScript, TypeScript, Ruby and Lua modules

Run `python -m forgepad --root ./my-project detect --profile scripts` to discover paired tests. Use `js`, `ts`, `rb` or `lua` instead of `scripts` to scan one language. Each pair runs in a separate WebAssembly guest after one confirmation for the displayed number of suites. No model is used. Only files listed by Forgepad are considered. The scanner rejects ambiguous suites, missing pairs for named tests and more than 16 suites. Modules without tests are skipped. Debugging uses a sibling test first, then the legacy generic root test when no local suite exists.

Name a test after its module, for example `src/price.js` and `src/price.test.js`. The generic `forgepad.test.js` also works in a folder with one JavaScript source. The scanner reports failing modules and case numbers, plus incomplete runs. When a failed check directly calls a recognized function, it also shows the candidate name, declaration line and test line. It cannot infer missing tests or follow imports between script modules. See [the real release comparisons](RESULTS.md) for measured coverage.

## Function candidates

Use one direct check per line, for example `check(subject.total(2), 4)`. The detector matches the failed case number to the test line and looks for a unique declaration in the paired module. It recognizes common function declarations, simple exports and Ruby methods. The location identifies the called function. The underlying fault could be in a helper, test or dependency. These hints do not authorize edits.

Loops, multiline assertions, ambiguous definitions, incomplete execution or truncated output can leave a case without a candidate. This is a text-based heuristic. Aliases, nested scopes, unusual comments and misleading guest output can produce incorrect hints.

## Use a project

In Start.cmd open a folder, select a .js, .ts, .rb or .lua file, describe the expected behavior and select the matching extension before choosing Sandbox debug. Specify a line span such as L11-13 to keep edits local. Leave it blank for a file up to 6000 characters. Review the proposed diff even when every check passes.

Add forgepad.test.js or forgepad.test.lua at the project root. A JavaScript file exports one synchronous CommonJS value via module.exports. A Lua file returns a value. Access it as subject in the test. Each call to check(actual, expected) compares primitive values. Use at least one check. Examples are in examples/duration, examples/numeric and examples/serialize.

~~~javascript
check(subject('2h'), 7200000)
check(subject('bad'), undefined)
~~~

~~~lua
check(subject.encode(nil), "null")
check(subject.decode("[1,2]")[2], 2)
~~~

~~~powershell
python -m forgepad --root examples/duration script-test ms.js
python -m forgepad --root examples/numeric debug index.js "Reject NaN and infinity" --test js --symbol L11-13
python -m forgepad --root examples/serialize debug json.lua "Encode nil as null" --test lua --symbol L54-56
python -m forgepad --root examples/numeric summary
~~~

The upstream examples already pass. Debug exits without asking a model when there is no failure.

~~~python
from forgepad import Client

def allow(root, checks):
    return input(f"Run up to {checks} WebAssembly checks for {root}? ") == "yes"

with Client("examples/numeric") as client:
    proposal = client.debug("index.js", "Accept finite numbers", profile="js",
                            symbol="L11-13", approve_wasi=allow)
    if proposal:
        print(client.repair_method, proposal.patch)
        client.apply(proposal, approve=lambda p: input("Apply? ") == "yes")
~~~

## Boundaries

Only the chosen module and its test script enter the script guest. No npm dependencies, require, Node APIs, DOM, native extensions or async test runner. Lua uses the legacy WASI imports mapped to Wasmtime preview1. Some Lua errors produce only a trap. The host trusts the supplied runtime archives only after digest checks. A fresh guest has a read-only /app, no inherited host credentials or network, a 128 MiB linear memory cap, fuel and timeout. The test harness shares a guest with the source. A misleading test or malicious program could fake a successful result. Work on trusted projects. Test output can enter model prompts. Manual host commands and custom SDK validators are outside this sandbox.

For a failed, repeated or unchanged model response on selected script lines, Forgepad may try one numeric replacement from a user instruction such as “Use 60 minutes” or invert a single simple return comparison. These edits use the existing check budget. They are heuristics and may be wrong. Review them separately. For Python feedback, hints use task wording and the selected function parameters. No model weights changed.

The SDK wheel requires FORGEPAD_WASI pointing to the extracted runtime-wasi folder. See WASI.md for Python support. Other languages currently receive navigation and keyword highlighting only.

## Provenance

QuickJS-NG [v0.18.0](https://github.com/quickjs-ng/quickjs/releases/tag/v0.18.0) qjs-wasi.wasm was checked against the release digest. Lua [5.4.6](https://www.npmjs.com/package/@antonz/lua-wasi/v/5.4.6) was unpacked from an integrity-checked npm archive. See the [build limitations](https://github.com/nalgeon/lua-wasi). Both SHA-256 values are pinned in forgepad/wasi.py. See the linked projects for runtime licenses.

Examples contain complete source modules from [ms 2.1.3](https://www.npmjs.com/package/ms/v/2.1.3), [is-number 7.0.0](https://www.npmjs.com/package/is-number/v/7.0.0) and [json.lua 0.1.2](https://github.com/rxi/json.lua/tree/v0.1.2), with their licenses. Forgepad supplies the tests. Only disposable copies receive injected faults.

## Native Ollama comparison edits

Single-line JS and TS selections up to 220 characters with a whitespace-delimited ordering operator can use a small menu of replacements. For two or three operators, the menu flips one direction at a time. The model can select only a listed option. This heuristic can miss the intended edit. Choose a wider span for other changes. Explicit reference attachments bypass this mode. See [0.7 experiments](RESULTS.md) for example packages and test counts.
