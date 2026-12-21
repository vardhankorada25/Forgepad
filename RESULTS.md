# Forgepad 0.6 preview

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
