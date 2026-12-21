# Forgepad 0.7 preview

## Local repair comparison on Windows x64

With Qwen2.5-Coder 1.5B and at most two attempts, the previous engine restored 0 of 3 new JavaScript examples. The new engine restored 3 of 3 with identical tasks, selected lines, injected errors and checks. The model picks a label from generated comparison edits. This measures a change in the repair system. The weights stayed the same. The examples informed development, including reducing the menu for multiple comparisons after clamp initially failed. This is a small development benchmark, with no estimate of general accuracy.

Run `python script_check.py --comparisons` after setting up the WASI runtimes and local model. The three packages are [clamp 1.0.1](https://www.npmjs.com/package/clamp/v/1.0.1), [is-natural-number 4.0.1](https://www.npmjs.com/package/is-natural-number/v/4.0.1) and [is-positive 3.1.0](https://www.npmjs.com/package/is-positive/v/3.1.0). The clamp harness adapts the five upstream tape assertions and adds three. The other two harnesses are custom.

Across all eight script modules, 66 checks passed on the originals. Each injected defect failed, and all eight repairs matched the original bytes, saved and rolled back in disposable copies. Three used model selection, one used generated Lua and four used the rule retries listed below. Run `python script_check.py` to repeat the full experiment.

## Upstream Python tests

Run `python project_check.py` to download four pinned source distributions from PyPI into memory. The script verifies SHA-256 before reading Python files and runs unittest inside WASI. No package installation or host import of upstream code is needed. The script also tests exact-name retrieval against these packages.

| Project | Active tests passed | Selection |
| --- | ---: | --- |
| [webcolors 1.11.1](https://pypi.org/project/webcolors/1.11.1/) | 36 | Default discovery. One comment abbreviated to avoid a credential filter false positive. |
| [pathspec 0.11.2](https://pypi.org/project/pathspec/0.11.2/) | 61 | Git ignore, wildmatch and MatchFileTest. The initial full run had 36 errors in two classes that create temporary directories. These are excluded from the read-only run. |
| [colorama 0.4.6](https://pypi.org/project/colorama/0.4.6/) | 38 | Five modules imported through a test adapter. Another 14 tests skipped upstream. |
| [roman 4.2](https://pypi.org/project/roman/4.2/) | 8 | Upstream tests.py moved into the discovery directory. |

All 143 active tests passed on the selected suites. The correct file ranked first in 15 of 15 exact symbol searches. Natural-language retrieval remains unmeasured. With `python project_check.py --repair`, the local model restored an injected boundary error in roman's toRoman function on the first selection. The eight upstream tests passed and the source remained unchanged on disk. These projects run independently of the older extracted more-itertools comparison.

## Release checks

All 76 tests passed with live WASI enabled on Windows x64. The SDK wheel passed proposal, save and undo checks. A 0.6 test project retained memory, history and undo both when reopened and when restored to a new directory. Read-only MCP discovery and symbol lookup passed. Windows rejected the Playwright Edge launch with EPERM. Docker was unavailable.

Both models passed independence.py. Single samples on the addition fixture took 5.44 s for 1.5B and 3.37 s for 0.5B, including 2.93 s and 1.63 s of reported loading, respectively. These are observations on one PC. The model server may benefit from OS caching. The calculator test repaired two functions and rolled back in 6.04 s with the Python test process restricted to loopback Ollama. Physical disconnected boot, other platforms, live external billing and vault validation remain open.

## 0.6 results retained for comparison


## Public module checks on Windows x64

Run python fetch_runtimes.py once, then python script_check.py with local qwen2.5-coder:1.5b. The experiment verifies each original, changes one expression in a disposable copy, checks for a failure and attempts a repair. It accepts only an exact restoration, then checks undo. Script fixtures use custom assertions. These are selected upstream modules with synthetic defects.

| Source | Checks | Successful repair |
| --- | ---: | --- |
| ts-extras arrayLast | 5 | Index rule |
| Rails Active Support Integer | 6 | Remainder rule |
| is-number | 13 | Comparison rule |
| ms | 9 | Literal rule |
| json.lua | 8 | Model |

All five passed restoration and undo. Test results depend on the prompts, model builds and examples. Rule retries consume the existing check budget. These examples are development fixtures and do not estimate success on unseen repositories.

## Remaining work

The release is a preview. Physical WAN-disconnected cold boot, separate clean-machine and Linux validation, live Docker and Playwright runs, paid provider billing, credential vault integration and broader independent benchmarks remain open.

## Historical Python regressions

The five more-itertools cases use extracted functions, local import shims and focused assertions. Upstream fixed versions passed the assertions. The initial single-attempt whole-file trial passed 3/5 for Qwen2.5-Coder 1.5B and 0/5 for 0.5B. With function scope and up to two attempts, the results were as follows.

| Case | 1.5B | 0.5B |
| --- | --- | --- |
| partition | Model | Invalid syntax, then guard on targeted rerun |
| exactly_n | Model | Guard |
| sliced | Model | Guard |
| split_after | Guard | Guard |
| zip_broadcast | Rejected signature | No progress |

The main run passed 4/5 and 3/5 respectively. After adding recovery from invalid syntax, only partition was rerun and both profiles passed it. Guards are rule-generated candidates checked in the guest. No model was retrained. This comparison changes both context and retry budget. See WASI.md for reproduction.

The source copy passed 68 tests with live WASI enabled. Local inference, the SDK approval and undo check and the calculator repair with Python network access restricted to loopback Ollama passed. This restriction applies to the test process and does not disconnect the laptop.
