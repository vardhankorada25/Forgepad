# Forgepad 0.10.32 preview

## Function completion on seven projects

`###########---------` **4/7 fresh function repairs passed withheld checks (57%)** with local Qwen2.5-Coder 1.5B. The previous SDK passed 4/7 on the same tasks.

| Project | Release pair | Files | Behavior | 0.10.31 default | 0.10.32 opt-in |
|---|---|---:|---|---|---|
| Reflex | 0.5.0 to 0.7.0 | 297 | Preserve HTTPS package URLs | Rejected | Rejected |
| GluonTS | 0.12.0 to 0.16.0 | 300 | Count forecast ties and return a float | Rejected | Budget exhausted |
| Transformers | 4.35.0 to 4.44.0 | 300 | Avoid copying RGB images | Passed | Passed |
| PyCaret | 3.0.0 to 3.3.2 | 96 | Name estimators wrapped around strings | Rejected | Rejected |
| Diffusers | 0.22.0 to 0.32.0 | 291 | Skip unit-weight layer scaling | Passed | Passed |
| awswrangler | 3.4.0 to 3.11.0 | 119 | Map binary columns to VARBYTE | Passed | Passed |
| PyVista | 0.40.0 to 0.45.0 | 124 | Use the shared airplane dataset loader | Passed | Passed |

Both versions ranked all seven targets first and passed the same four tasks. The opt-in mode solved PyVista on its first attempt and the other three through the test-assisted retry. The default path solved all four without the retry. Both repeated existing logic on Reflex and PyCaret. On GluonTS the previous version returned an invalid function and the experimental path exhausted its budget. The score exceeds 50% on this sample but shows no improvement over the default. The new mode remains opt-in.

We froze the SDK before selecting these projects. SHA-256 over sorted forgepad/*.py contents with LF endings was 3d61130ca34c75a6bb9171a6b36ce737d2f6d201d2b327bbc3ef997e372bf47f. This experiment prefills the function header, allows the usual test-assisted retry and can use a final expression completion. Each SDK had at most three attempts per task with the same local model. The earlier SDK files were checked against the 0.10.31 wheel.

We selected seven short historical behavior changes from projects new to our recorded benchmarks. These include API changes and optimizations. Exposure during model training is unknown. The tasks describe expected behavior. The visible fixture names the function, helping localization. There are no per-project repair rules in this experiment.

Each snapshot includes the complete target file, a loader and up to 298 other source files. Python WASI runs only the target function with minimal substitutes for optional dependencies, including image classes, model layers and a dataset loader. Each old release failed the visible and withheld tests separately. Each newer release passed both. Only visible tests enter the repair loop. Passing these small, manually selected cases cannot establish a general project-level success rate.

Run `python completion_check.py --controls-only` with Python WASI configured. Omit that flag for inference. Add `--baseline` for the current default path or `--cache DIR` for pinned wheels. GitHub CI checks the release controls. The inference scores come from local Ollama.

# Forgepad 0.10.31 preview

## Completing the final return expression

`#############-------` **2/3 targeted return-expression repairs passed withheld checks (67%)** with local Qwen2.5-Coder 1.5B. The previous SDK passed 2/3 on the same tasks.

| Project | Release pair | Snapshot files | Behavior checked | 0.10.30 | 0.10.31 experimental |
|---|---|---:|---|---|---|
| Manim | 0.17.0 to 0.19.0 | 152 | Stop consuming after a type mismatch | Passed | Passed |
| Wagtail | 5.2 to 6.3 | 300 | Serve SVG with the correct content type | Passed | Passed |
| Polars | 1.35.0 to 1.39.0 | 184 | Reject an incomplete final group | Budget exhausted | Budget exhausted |

Both versions ranked all three targets first and solved the same two tasks. The experimental version solved both with the first return completion. This exceeds 50% on this narrow sample but shows no gain over the baseline. The previous five-case experiment covered different behaviors and is not directly comparable. The default remains unchanged.

We froze the SDK before selecting the projects. SHA-256 over sorted forgepad/*.py contents with LF endings was ff3a4e45ce3293d7fc74d3cfd510155988c7d2ae9e90342f35c8693cffd63873. The opt-in first attempt asks for just the final expression. No project-specific repair rules or extra attempts were added. Each SDK had up to three attempts on each case with the same local model.

We manually selected short historical changes to terminal returns from packages new to this benchmark. Training exposure is unknown. These tasks provide explicit requirements. The visible fixture names the function, which helps automatic localization. We retained the full target file and up to 299 other files including a loader. Only the selected function ran in Python WASI with fixture dependencies, including simulated HTTP responses and icons for Wagtail. This does not measure full application integration or general repair accuracy.

Both visible and withheld tests failed on each old release and passed on its newer release. We corrected the Wagtail fixture's shared icon state during control validation before model scoring. Only visible tests enter the repair loop.

Run `python expression_check.py --controls-only` with the Python WASI runtime configured. Omit the flag for local inference. Use `--baseline` to disable expression completion on the current SDK. For the historical comparison we loaded SDK files verified against the previous wheel. Use `--cache DIR` for pinned release wheels.

# Forgepad 0.10.30 preview

## Fixed demonstrations on the third local attempt

`####----------------` **1/5 fresh experimental repairs passed withheld checks (20%)** using local Qwen2.5-Coder 1.5B. The previous SDK passed 1/5 on the same projects.

| Project | Release pair | Snapshot files | Behavior checked | 0.10.29 | 0.10.30 |
|---|---|---:|---|---|---|
| Rasa | 3.5.0 to 3.6.20 | 266 | Rank archives by modification time | Scope rejected | Scope rejected |
| napari | 0.4.17 to 0.5.6 | 300 | Exclude linked layers outside the list | Budget exhausted | Budget exhausted |
| Flytekit | 1.9.0 to 1.15.0 | 188 | Recognize test module suffixes | Budget exhausted | Unchanged |
| xonsh | 0.13.4 to 0.19.0 | 127 | Handle a missing read handle | Pass | Pass |
| Buildbot | 3.6.0 to 4.0.0 | 300 | Return timezone-aware UTC time | Unchanged | Invalid format |

All five targets ranked first. The experiment tied the baseline at 20%, below the goal of more than 50%. After testing, we made the new behavior opt-in with `demonstration_retry=True` and retained the previous default.

The experimental SDK was frozen before project selection. SHA-256 over sorted forgepad/*.py contents with LF endings was 5b9628c66e87b6a07e4ab0218a5b425a834e9d89b76e39b9c0fd98a0a6d9f600. Two fixed toy examples demonstrate changing an expression and adding a guard. No project-specific edits, training or extra model calls were added.

We manually selected five short historical changes in projects new to this benchmark. Model training exposure is unknown. Both versions have up to three attempts with the same local model. Earlier attempts can solve a case before the new retry runs. Five selected tasks cannot establish a general success rate or isolate the effect of examples.

Both checks failed on each old version and passed on each new version. The task and visible test identify the desired behavior. The test references the target and automatic localization must rank it first. Only the selected function runs in Python WASI, with stand-ins for dependencies as needed. Snapshots contain up to 300 filtered files including the loader. The model has no access to withheld checks or later implementations. These tests do not cover full upstream suites.

Run python demonstration_check.py --controls-only for the 20 sandbox controls. Omit --controls-only for inference. Use --cache DIR with distribution-version.whl files to avoid downloads. For the baseline put the previous SDK first on the Python import path and use the same harness with --baseline. A repair miss produces a nonzero exit status.

# Forgepad 0.10.29 preview

## Smaller prompts for local Python repair

`#####---------------` **1/4 fresh repairs passed withheld checks (25%)** with local Qwen2.5-Coder 1.5B. The previous SDK passed 0/4 on these projects. The earlier 0/4 replay reached 1/4.

| Project | Release pair | Snapshot files | Historical change | 0.10.28 | 0.10.29 |
|---|---|---:|---|---|---|
| HoloViews | 1.16.0 to 1.20.0 | 143 | Filter both cell and line magics | Repeated | Pass |
| pymatgen | 2023.12.18 to 2025.1.24 | 251 | Reject unequal input lengths | Failed withheld | Repeated |
| plotnine | 0.10.1 to 0.14.1 | 154 | Chain the original lookup error | Repeated | Repeated |
| MNE | 1.3.1 to 1.9.0 | 300 | Migrate a NumPy membership call | Scope rejected | Scope rejected |

The target of more than 50% remains open. Repeated means no new structural change. Scope rejected means the response failed a signature or single-function check.

The new native prompt focuses on executable code. The SDK restores the original interface and docstring before validation. It was frozen before selecting the four projects. SHA-256 over sorted forgepad/*.py contents with LF endings was `dbff0eb4aba51f29db909339296a8761db2e2a455fd28ab2b3c37abe9933d556`. No project-specific repair rules were added.

All four projects were new to the benchmark. Model training exposure is unknown. We manually chose short historical behavior changes including compatibility updates. Each older function failed both visible and withheld checks independently, and each newer function passed both. The model saw a task description and could receive approved visible test context. It had no access to the newer implementation or withheld checks. The visible test names the target, and automatic localization must rank it first. Snapshots contain filtered source files and a test loader. Only the target function runs in Python WASI with supplied dependencies. The harness checks that source files stay unchanged. Four focused cases do not measure full-project reliability or establish a general repair rate.

The separate replay of vocabulary_check.py passed pandas including withheld cases. Bokeh returned an invalid scope, Matplotlib exhausted the budget and statsmodels returned unchanged logic. The prior default replay scored 0/4. Local generations can vary even at zero temperature.

Use `python compact_check.py --controls-only` for release checks or `python compact_check.py` for controls plus local inference with up to three attempts. Use `--cache DIR` with distribution-version.whl files to avoid downloads. Compare with the same harness and the previous wheel first on the Python import path. A missed repair gives a nonzero exit status.

# Forgepad 0.10.28 preview

## Skipping repeated local repairs

`#####---------------` **1/4 experimental repairs passed withheld checks (25%)** on four fresh projects with local Qwen2.5-Coder 1.5B. The previous SDK passed 1/4. The final default replay passed 0/4.

| Project | Releases | Snapshot files | Behavior | 0.10.27 | 0.10.28 experiment | Default replay |
|---|---|---:|---|---|---|---|
| Bokeh | 3.1.0 to 3.7.0 | 300 | Use an aware UTC epoch | Pass | Pass | Signature or scope rejected |
| Matplotlib | 3.7.1 to 3.10.0 | 149 | Recognize parenthesized sketch settings | Repeated | Budget exhausted | Repeated |
| pandas | 2.0.0 to 2.2.3 | 288 | Migrate the annual frequency prefix | Withheld failure | Withheld failure | Withheld failure |
| statsmodels | 0.13.5 to 0.14.4 | 300 | Nonpositive degrees of freedom in AICc | Repeated | Rebuild rejected | Repeated |

All three runs ranked all targets first. The experimental third attempt omitted the failed implementation after a repeated answer. It did not improve the score, so it is opt-in. The default now filters structurally repeated logic before validation. This prevents redundant sandbox runs but cannot force the model to produce a useful change. The final replay reused the same cases. Bokeh varied across runs, so the difference cannot be attributed to the filter alone. The previous 2/4 used different projects. The goal of exceeding 50% remains open.

The experimental SDK was frozen before selecting the four cases. SHA-256 over sorted forgepad/*.py contents with LF endings was `e68fad1575ec34c5a068be12dcb758792ad33e0accc206f4e19b4a40c6cd74f1`. The final SDK fingerprint after making the experiment optional is `cd63f134604fbb6c64c7329a338515c6109f85023a0fa13b4d35dfd5757f4b7f`. No project-specific repair rules were added. We manually selected short historical behavior changes, including migrations. All projects were new to this repair benchmark. Model training exposure is unknown. This is too small a sample to estimate general accuracy.

Each visible and withheld test failed independently on the older function and passed on the newer function. The same compatibility setup was used for both, including the timezone-aware epoch for Bokeh. The visible test names the target and the task describes the change. Inference cannot access the newer implementation or withheld checks. Snapshots contain filtered source files and a loader. Only the selected function runs in Python WASI with supplied dependencies. The runner checks for source changes. These checks do not run full upstream test suites.

Run `python vocabulary_check.py --controls-only` to verify the pinned releases and `python vocabulary_check.py` for up to three local attempts per project. Add `--vocabulary` to test the experimental third request. Supply `--cache DIR` for predownloaded wheels named distribution-version.whl. For comparison, use this same harness with the 0.10.27 package first on the Python import path. A missed repair gives a nonzero exit status.

# Forgepad 0.10.27 preview

## Recovering exact copies of approved tests

On the second set, standard local Qwen2.5-Coder 1.5B passed 2/4 with up to three attempts per case. Experimental body-only mode passed 0/4 and remains off by default. Both modes ranked all four functions first. Each old release failed both checks independently and each newer release passed both. These are focused function checks on filtered snapshots. The sample is too small to estimate general repair accuracy.

| Package | Versions | Snapshot files | Behavior | Standard | Body only |
|---|---|---:|---|---|---|
| DVC | 2.40.0 to 3.59.0 | 250 | Retire legacy filename | Pass | Repeated |
| Optuna | 3.1.0 to 4.2.0 | 178 | Missing objective values | Unchanged | Repeated |
| Sentry SDK | 1.20.0 to 2.24.0 | 90 | Missing tracing options | Pass | Invalid |
| pyinfra | 2.5 to 3.2 | 115 | Include parent dictionaries | Unchanged | Repeated |

A separate synthetic rectangle-area probe showed Qwen returning a correct function plus the supplied test. The final SDK strips only a trailing structural copy of the approved test method or its full statement list after a function. It still validates the interface. It withholds the example on the first body request and distinguishes unchanged answers from malformed ones. The same probe then returned a valid implementation. A second synthetic example still repeated the old logic.

We froze this revision before selecting the second set. The final SDK fingerprint is `9d958120cc4c8a8195121fd3131199c66008fd7bf95509f4b792c17bc57c6f85`. Use `python echo_check.py` with the same flags and setup as below. The two cohorts differ in difficulty and behavior. A difference between them cannot establish a gain caused by the code change.

## First cohort before echo handling

On the first set, standard mode passed 1/4. All four final body-only responses were invalid or repeated the original logic.

| Package | Versions | Snapshot files | Behavior | Standard | Body only |
|---|---|---:|---|---|---|
| Streamlit | 1.25.0 to 1.45.0 | 254 | Recognize named tuple subclasses | Rejected | Invalid or repeated |
| LangChain Core | 0.2.40 to 0.3.70 | 163 | Deduplicate by document ID | Rejected | Invalid or repeated |
| Great Expectations | 0.18.1 to 1.4.0 | 300 | Keep include_config in configuration tuples | Unchanged | Invalid or repeated |
| SQLMesh | 0.80.0 to 0.160.0 | 205 | Sort rendered collection values | Pass | Invalid or repeated |

The SDK was frozen before selecting cases. SHA-256 of sorted forgepad/*.py contents concatenated with LF endings was `b6db767f49eba550a97808d987650bbca231c17dad655bfe02d3d309f96c930b`. No per-project repair rules were added. Four manually selected, short behavior changes from projects new to this benchmark include API migrations. They are not all confirmed upstream bug reports. Model training exposure is unknown. During setup, controls caught a reversed SQLMesh expectation. We corrected the fixture before inference. All four older releases failed visible and withheld tests separately. All four newer releases passed both.

Each snapshot includes the test loader and up to 299 filtered source modules. The task description describes the desired behavior. The visible test names the target. Automatic localization must rank the right function first and the harness checks that files remain untouched. The repair loop cannot see the newer implementation or withheld tests. Only the selected function runs with supplied dependencies inside Python WASI. These checks do not cover full upstream suites, open-ended bug discovery or compatibility with untested inputs.

The commands below run the current SDK. They will not recreate the earlier model responses exactly. For the first cohort we ran the body-only mode first and standard mode second with local Qwen2.5-Coder 1.5B, up to three attempts per case. Body mode constrains JSON and limits replies to 512 tokens. Standard mode allows 1024. For reproduction, run `python body_check.py --controls-only` for pinned release checks, then `python body_check.py` and `python body_check.py --baseline` for inference. Use `--cache` with the eight pinned wheels to avoid downloads. A missed repair gives a nonzero exit status.

# Forgepad 0.10.26 preview

## Rebuilding a function from a failing test

Local Qwen2.5-Coder 1.5B passed **0/5 with rebuilding enabled and 0/5 with standard retries**. This did not clear 50%. The earlier 2/4 used different projects. Five hand-selected cases cannot predict accuracy across projects. Both runs used the same frozen SDK and three-attempt limit. Rebuilding changes only the second attempt when there is an approved failing example. It supplies the task, skeleton, documentation and referenced names while withholding the faulty body and previous attempts.

The experimental run went first. All five targets ranked first. Three repairs ended in signature or function scope rejection. The Datasets rebuild passed the visible example and failed the withheld check. Pydantic timed out on the initial model request before rebuilding could start. We counted that case as a miss and resumed with the remaining two projects. The published harness counts timeouts and continues. No repairs were tuned or rerun to improve the score.

| Project | Releases | Snapshot files | Behavior | Standard | Rebuild enabled |
|---|---|---:|---|---|---|
| OpenAI Python | 1.40.0 to 1.90.0 | 300 | Non-class inputs | Rejected | Rejected |
| Textual | 0.60.0 to 1.0.0 | 197 | Partial arguments | Rejected | Rejected |
| Pydantic | 2.5.0 to 2.11.0 | 90 | Snake case boundaries | Truncated | Timeout |
| Datasets | 2.14.0 to 3.6.0 | 101 | Local filesystem subclasses | No structural change | Failed withheld |
| Hugging Face Hub | 0.23.0 to 0.34.0 | 70 | Scalar dictionary keys | Rejected | Rejected |

We froze the SDK before selecting projects. SHA-256 of sorted forgepad/*.py contents concatenated with LF endings was `f8ab61a141d49cabedea0dd18fda97fc114b231f303831f14b7e8101a6a3d310`. No project-specific repair logic was added. We manually chose short reproducible behavior changes from five packages new to the published comparisons. During setup the source filter excluded two other candidate modules in Pydantic and Hugging Face Hub. Training exposure is unknown.

Each filtered snapshot includes a test loader and at most 299 package modules. Forgepad used a task description, automatic localization with target approval and one visible test. The visible test identifies the function. The newer implementation and withheld assertions were unavailable to the repair loop. Python WASI ran isolated functions with supplied dependencies. For every pair the old release failed both checks and the newer one passed both. A repair must stay within the selected function, leave the tree untouched and pass both checks. These are focused regression tests, not full package suites. Passing them does not establish compatibility with all upstream inputs.

Run `python contract_check.py --controls-only` with the Python WASI runtime. For local inference use `python contract_check.py` and repeat with `--baseline` to disable rebuilding. Both use up to three attempts. The script exits nonzero for any missed case. The first run needs the ten pinned public wheels or a populated `--cache` directory. No third-party inference is needed.

# Forgepad 0.10.25 preview

## Structured line edits

With approved test context, the native Python repair loop can now request a structured edit on attempt four. The default remains two. Ollama selects an eligible statement line, an operation and code. Forgepad restores indentation and preserves surrounding source. The usual function checks and WASI verification still apply.

We froze the experimental SDK before choosing cases. Its SHA-256 of sorted forgepad/*.py contents concatenated with LF endings was `bc1565f3d21822cdb9f33de6c718f4b6b541031fe2d2bdd4a0b781e59ddf4437`. We manually selected short behavioral differences from cached release pairs absent from previous published benchmarks. Training exposure is unknown. The source filter excluded an additional yt-dlp cookies module during setup before inference. No project-specific repair rules were added.

| Project | Releases | Behavior | 0.10.24 (3 attempts) | Experiment (3 attempts) | Final replay (4 attempts) |
|---|---|---|---|---|---|
| Faker | 12.0.0 to 33.0.0 | Missing module location | Pass | Pass | Pass |
| dateparser | 1.1.1 to 1.2.2 | Negative timestamp parser | Fail | Fail | Fail |
| yt-dlp | 2023.3.4 to 2025.3.31 | Division involving zero | Fail | Fail | Fail |
| OpenStack SDK | 1.0.0 to 4.5.0 | Distinguish files from directories | Pass | Fail | Pass |

Both three-attempt builds located all four targets. The previous version passed Faker and OpenStack (2/4). The experiment passed Faker using the original model path (1/4). It rejected an unchanged function for dateparser and invalid or repeated line edits for yt-dlp and OpenStack. We restored the previous third attempt and moved structured editing to attempt four.

We then replayed these known cases with up to four generations (SDK fingerprint `ffce10a19ebdd65e6e2f74a923e55df5c704f0c62192d456099ca9edb36957f3`). The replay tied the baseline at 2/4. OpenStack was resumed separately after an interruption. Neither pass came from the new editor. The earlier 33% came from different tasks. This comparison does not establish an accuracy improvement.

All runs used local Qwen2.5-Coder 1.5B and automatic localization. Each older snapshot contains 200 Python files including the complete target module and a test loader. The loader executes just the selected function with controlled dependencies inside WASI. These are function checks, not upstream application suites. The task describes desired behavior. The reference implementation and withheld test are absent from the repair workspace. Both control tests failed on each old version and passed on its newer counterpart. OpenStack 4.5.0 also failed an extra check where disk is a directory and disk.raw is a file. We kept that check in all SDK scoring runs, outside the release controls. A pass requires the correct first target, visible success, a change confined to that function, unchanged project files and withheld success.

Run `python structured_check.py --controls-only` for pinned controls or use `python structured_check.py --attempts 4` for the final replay. The experiment was an intermediate build. For cached wheels use `--cache DIRECTORY` with distribution-version.whl filenames. Hashes are verified before use. The live command returns nonzero unless every task passes.

Local Windows unittest discovery ran 249 tests. 238 passed, 10 skipped and one failed during setup because Windows denied hard-link creation in test_external_link.

# Forgepad 0.10.24 preview

## Feedback after rejected edits

The native Python retry now distinguishes repeated logic from invalid syntax using fixed feedback. It preserves the approved generation limit. A regression test checks prompt content, token accounting and the fallback for unknown messages.

Before selecting cases we froze the SDK at `ea3fa9f6aab8d03c31ea3aae458cf67bac9d1d9cbb136513ffeff8d4ac340913` (SHA-256 of sorted forgepad/*.py contents concatenated with LF line endings). We chose three short behavioral changes by inspecting cached upstream releases absent from prior published benchmarks. This is a small, deliberately selected sample. We cannot establish what the model saw in training.

| Project | Versions | Older snapshot modules | Behavior | 0.10.23 | 0.10.24 |
|---|---|---:|---|---|---|
| tox | 4.0.0 to 4.24.2 | 102 | Overlapping factor groups | Fail | Fail |
| Twisted | 22.4.0 to 24.11.0 | 350 | Comment escaping | Fail | Fail |
| SQLFluff | 2.1.0 to 3.3.0 | 201 | Table alias policy | Pass | Pass |

Both versions located all three functions and passed only SQLFluff. Both rejected unchanged logic for tox and Twisted. The first set ran on the intermediate build above.

## Shorter third prompt

For a separate comparison we removed test setup, failure details and prior edits from the third prompt only. This still uses the original scoped function and task. We froze that SDK before choosing three additional projects. Its fingerprint is `205065bf2f3589f0a0a275e6aefcae42e7d30a285846c540dee23bbd79bda5d8`. We did not rescore the first set.

| Project | Versions | Older snapshot modules | Behavior | 0.10.23 | 0.10.24 |
|---|---|---:|---|---|---|
| setuptools | 65.0.0 to 78.1.0 | 169 | Skip deprecated entry point | Fail | Fail |
| Hatch | 1.7.0 to 1.14.0 | 86 | Default stream timeout | Fail | Fail |
| Sanic | 22.3.0 to 24.6.0 | 70 | Inheritable server socket | Pass | Pass |

The candidate located all three functions. It exhausted its budget on setuptools, failed the signature or single-function check on Hatch and passed Sanic. The tests use stand-ins for entry points, streaming requests, files and sockets. The baseline selected all three functions and passed only Sanic. These results do not demonstrate accuracy above one third.

## Reproduction

Run `python feedback_check.py --controls-only` and `python requirements_check.py --controls-only` to verify the pinned wheels against both test sets. Each old release failed both and each new one passed both. Omit the flag for local Qwen2.5-Coder 1.5B. To compare, run the same scripts outside the checkout with the previous wheel installed. Each model run gets the same behavior request, visible test context and up to three generations. A pass requires the withheld checks after visible validation. The earlier 2/6 result used different projects and mixed budgets.

The filtered snapshots include the full target file and guest loader, with up to 348 additional modules. WASI executes the selected function with controlled inputs, including substitutes for tox factor expansion and SQLFluff segments. The visible harness references the target, which helps localization. The checks do not cover entire packages.

# Forgepad 0.10.23 preview

## Compact assertion feedback

The two-attempt SDK was frozen before case selection. Fingerprint `237fd4933dc7f896493494ab0e25c68ad3f21c992260219ed1370616e65ad22d` uses the same method as below. For a single short unittest assertion, the initial native local Python generation can now use the assertion and diff instead of the traceback. Ambiguous or large failures keep their original context. The change adds no project-specific rules.

| Project | Releases | Older snapshot modules including loader | Behavior | 0.10.22 | 0.10.23 |
|---|---|---:|---|---|---|
| Kedro | 0.18.8 to 0.19.10 | 128 | Nonexistent child under a regular file | Fail | Fail |
| mitmproxy | 8.0.0 to 11.0.2 | 210 | Sequence type rendering | Fail | Fail |
| pydicom | 2.2.0 to 3.0.1 | 68 | Float and double pixel tags | Pass | Pass |
| Scrapy | 2.8.0 to 2.13.0 | 164 | Asynchronous iterators | Fail | Fail |

Both versions selected the expected function first on all four projects. Both passed only pydicom. Neither produced a structurally new repair for Kedro. Both ran out of attempts on mitmproxy and Scrapy. Compact assertion feedback did not improve this score.

Run `python release_pairs_check.py --controls-only` for pinned upstream controls. Omit the flag for local qwen2.5-coder:1.5b generation. For the baseline, copy the benchmark scripts outside the checkout and use the installed 0.10.22 wheel. Both runs use two attempts per project and the same test context option. Each older version failed both visible and withheld tests. Each newer version passed both. A gzip case was excluded before scoring because the WASI guest lacks zlib.

These projects were new to this benchmark. Training exposure is unknown. The same guest loader and approval rules described below apply. Tests inject selected dependencies (including collections.abc for mitmproxy), so passing does not establish correct imports in production. Only the selected function executes in WASI. Snapshots retain the target file and filter unrelated modules. Small samples and model variability limit generalization. Treat all four as known cases from now on.

## Three-attempt comparison

After the first set, we corrected a separate retry bug. Two consecutive rejected replies could end a local Python repair early despite an approved budget of three or more. When failing test context is available, later attempts now use distinct instructions while preserving the original budget. The default stays at two. An SDK test uses simulated replies to reproduce two rejections followed by a valid repair and checks the token count and untouched source.

Before selecting this second set, the final SDK was frozen at fingerprint `a8a1710633cf1ec0825c7a2db98e47cef73627f46a4c117b79725d45e02a3afb`. Use `python retry_pairs_check.py` with the same setup as above. Both versions get up to three generations. The first set was not rescored.

| Project | Releases | Older snapshot modules including loader | Behavior | 0.10.22 | 0.10.23 |
|---|---|---:|---|---|---|
| SQLGlot | 18.0.0 to 26.0.0 | 73 | SQL arithmetic precedence | Fail | Fail |
| pyglet | 2.0.0 to 2.1.3 | 185 | User font lookup | Pass | Pass |

Both versions ranked both functions first and passed only pyglet. SQLGlot produced no new structural change. The pyglet fixture supplies the registry and system font provider. These two cases also passed the old-fails and new-passes controls. Neither comparison demonstrates a general increase in repair accuracy.

## macOS worker

A previous macOS script worker exited with signal 11 and no Python frame. The macOS script path now uses serial compilation and Unix signal handling instead of Mach exception ports. After flushing output and closing native resources the disposable worker exits directly. Unexpected exits still fail validation. The hosted workflow repeats the eight-module test five extra times, naming each fixture on failure. This mitigates suspected native teardown issues. The original cause remains unconfirmed.

# Forgepad 0.10.22 preview

## Automatic Python repair on larger snapshots

The experimental SDK and retry prompt were frozen before choosing these four cases. No project-specific fixes were added. The experimental SDK fingerprint is `ac2e9478c966dbbf73f043f06bf2acaa0ef1f68c44732c57f64ea0efff779741` (SHA-256 of sorted forgepad/*.py contents concatenated with LF line endings). The projects are new to this evaluation. Model training exposure is unknown.

| Project | Releases | Older snapshot modules including loader | Behavior | 0.10.21 | Experiment | 0.10.22 replay |
|---|---|---:|---|---|---|---|
| Astroid | 2.15.0 to 3.3.8 | 99 | Python stub discovery | Pass | Pass | Pass |
| discord.py | 2.0.0 to 2.5.0 | 107 | Additional select menu types | Pass | Pass | Pass |
| Pylint | 2.15.0 to 3.3.7 | 175 | Byte regex formatting | Pass | Fail | Fail |
| RDFLib | 6.0.0 to 7.1.3 | 105 | URI path separator escaping | Fail | Fail | Fail |

Both initial runs ranked the expected function first on all four projects. The previous wheel passed 3/4. The experiment passed 2/4, producing no structural change on Pylint. Both exhausted the repair budget on RDFLib. We reverted the experimental wording globally and retained only annotation recovery. The resulting preview (SDK fingerprint 7e3b3410dcb57e2754880de8ec9b9a02314de815b4257d2d2cf48d097ee08949) passed 2/4 on replay. Pylint still failed after reverting the wording, so the cause of that difference remains uncertain. This replay used known cases. No improvement on unseen projects has been demonstrated.

A controlled regression test in tests/test_evidence.py feeds identical simulated local replies to both SDKs. The 0.10.21 wheel rejected the missing annotations. The new preview restored them and proposed the correct edit without writing it.

Use `python module_pairs_check.py --controls-only` to check the pinned release pairs. Omit the flag for the live local run with qwen2.5-coder:1.5b. For cached wheels pass `--cache DIRECTORY` with files named `distribution-version.whl` as listed in DATA. To compare versions, run the identical scripts outside the checkout with the corresponding installed SDK.

Both visible and withheld checks failed on older releases and passed on newer releases. The benchmark supplies a behavior request and a visible test. Its loader references the target path and symbol, so the ranking test has useful clues. The approval callback only accepts the correct first choice. Two generation attempts are allowed. A pass requires success on a separate withheld test method with multiple assertions. Snapshots contain filtered source trees and complete target files. Inside WASI the loader executes only the selected function with minimal dependencies or stand-ins. This measures specific behavior changes, including added features. It does not establish whole-package correctness or a general accuracy rate. Do not use these cases as fresh evidence again.

# Forgepad 0.10.20 preview

## Can the failing test improve a local repair?

The optional `test_context` argument lets the native Ollama route include one failing test method on a Python function retry. The initial request follows the existing repair path. The retry spends the existing attempt budget. No new package-specific rules were added.

### Second round, frozen retry policy

Qwen2.5-Coder 1.5B scored 2/3 with both 0.10.19 and 0.10.20. Both solved Azure and BigQuery on the normal path. Neither changed SQLAlchemy successfully. The 0.5B comparison scored 0/3 on each version. These data show no fixed-model accuracy improvement.

An additional 0.10.20 run starting at 0.5B with `--model qwen2.5-coder:0.5b --larger-retry` scored 1/3. Azure passed after switching to 1.5B. BigQuery passed visible validation but failed withheld checks. SQLAlchemy had no structural change. This comparison changes the model and does not isolate the effect of the prompt. Prefer 1.5B from the start when it fits. Three cases are too few to estimate general accuracy.

| Project | Compared releases | Older snapshot modules | Behavior |
| --- | --- | ---: | --- |
| Azure CLI Core | 2.40.0 to 2.72.0 | 68 | Use the public command context for subscription locations |
| Google Cloud BigQuery | 3.4.0 to 3.30.0 | 40 | Parse both lists and mappings of field descriptions |
| SQLAlchemy | 2.0.0 to 2.0.40 | 205 | Handle a missing opposing operator for high custom precedence |

The proposal code was fixed before selecting these tasks. SHA-256 of concatenated forgepad/*.py files in sorted filename order with LF endings was `797c30abd51b4b80fea5084d990dcfc39647d21ff80c9b2e51aa26a1e89d6036`. The Azure control initially stopped on a different assertion than expected. We reordered the independent assertions before generation to check the missing attribute first.

### First round, discarded prototype

An earlier frozen prototype put the method in the first request as well as retries. With Qwen2.5-Coder 1.5B the published 0.10.19 wheel passed dbt-core and Deluge (2/4). The prototype passed only dbt-core (1/4). Its Deluge edit failed the separate check. With 0.5B neither approach recorded a verified success. The baseline stopped on the Deluge function boundary check after three rejections. A diagnostic repeat also failed separate validation. The prototype failed separate validation on Deluge and made no structural change on the other three. These observations informed the retry policy and are excluded from the second round score.

| Project | Compared releases | Older snapshot modules | Behavior |
| --- | --- | ---: | --- |
| pip | 22.0 to 25.1 | 470 | Multiple macOS data paths |
| dbt-core | 1.4.0 to 1.9.0 | 158 | Whitespace in Git revision output |
| xarray | 2022.12.0 to 2025.1.0 | 82 | Fallback to h5py vlen metadata |
| Deluge | 2.1.1 to 2.2.0 | 143 | Integer port bounds |

### Scope and reproduction

These projects were new to this benchmark. Training data exposure is unknown. We selected small behavior differences from released Python wheels. These include compatibility changes. No claim is made about upstream issue classification. Each task supplies the target file, function and behavior. Filtered modules are staged, but the target module is reduced to the upstream function and dependency substitutes. Examples include a location lookup, schema field converter and operator table. Package initialization is bypassed. This measures focused repair inside larger snapshots, without testing bug localization or full applications.

The visible and withheld checks run separately in Python WASI. Both must fail on the older release and pass on the newer one. Each repair gets two attempts. The withheld test stays outside the model workspace and runs only on a proposal that clears visible validation and scope checks. Nothing is applied. GitHub Actions runs controls without model inference.

Run `python paired_check.py --controls-only` with the WASI runtime installed. For local inference use `python paired_check.py --round second --model qwen2.5-coder:1.5b`. Compare with the same scripts outside the checkout using installed 0.10.19 and `--baseline`. Use `--cache DIRECTORY` for offline copies named distribution-version.whl. The harness verifies SHA-256 digests. A nonzero exit indicates incomplete success. Running the first set now tests the shipping policy, not the discarded prototype.

# Forgepad 0.10.19 preview

## True division and four new Python release comparisons

The known mypy 1.0.0 case passed locally with Qwen2.5-Coder 0.5B and the new opt-in return type change. Both controls also passed against the 1.0.0 and 1.15.0 pair. The extra test checks the annotation, negative and integral results, zero divisors and unchanged operators. This is a focused constant-folding repair. Downstream compatibility with the full mypy project remains untested.

| Project | Compared releases | Older snapshot modules | Behavior |
| --- | --- | ---: | --- |
| Distributed | 2022.12.1 to 2024.12.1 | 140 | Check each dictionary key's type and retain nested value checks |
| Dagster | 1.3.0 to 1.9.0 | 512 | Test column membership using row keys and preserve false values |
| Lightning | 2.0.0 to 2.4.0 | 412 | Inspect the original hook under a wraps decorator |
| Celery | 5.2.0 to 5.5.0 | 142 | Distinguish fresh, started and closed generators without frame offsets |

The first three tasks scored 0/3 before protocol-specific edits. Distributed exhausted the budget. Dagster and Lightning returned unchanged functions. After tuning, all three passed the visible and separate tests. The revised SDK then scored 0/1 on Celery, leaving the function unchanged. The first generator-specific edit was blocked by the phrase "Avoid frame offsets". Recognizing this constraint brought that retest to 1/1. These projects were new to this benchmark. Training exposure is unknown.

The SDK uses syntax and task checks to construct a proposed edit and a local model to confirm a constrained choice. Prompt selection was part of tuning. For example, early prompts selected floor division or declined a generator state question. The current prompts ask for an operator or API. All five examples are now development cases. No general accuracy estimate follows from these retests.

Run `python signature_check.py --controls-only` to verify the four pinned pairs, then omit the flag for local repair. Use `python graph_check.py --project mypy` for the earlier case. The harness supplies the file, function and task with up to two attempts. It runs focused checks in WASI, confirms the older release fails and the newer passes, then checks the proposal separately. It leaves the fixture unchanged. The model does not localize the fault.

Module counts describe staged source after filtering. Package startup is bypassed. Lightning uses the original target module. The other three cases extract an original function with deferred annotations and Celery adds the inspect import. Cluster services, database integrations, training jobs and complete project suites were outside these tests.

# Forgepad 0.10.18 preview

## Duplicate visits and three other Python release comparisons

The [previous SDK](https://github.com/vardhankorada25/Forgepad/commit/cf78b7273db34076255bb531c252b1f36d4df407) returned unchanged functions for both initial tasks. The new repair looks for a single yield followed by adding the same variable to a local set. Qwen2.5-Coder 0.5B chooses the loop action. Only a decision to continue permits the proposed guard. The first prompt failed on NLTK. Rewording the question and dropping the redundant yield choice produced the passing proposal.

| Package | Versions | Earlier files staged | Result |
| --- | --- | ---: | --- |
| NLTK | 3.6.7 to 3.9.1 | 328 | Passed after tuning. The walk visits each node once even with repeated edges. Depth limits still apply. |
| mypy | 1.0.0 to 1.15.0 | 161 | Missed. The two-attempt budget ended without a verified true division branch. Upstream also widened the return annotation, which scoped repairs preserve. |
| Dask | 2022.12.1 to 2024.12.1 | 90 | Passed after tuning. Zero overlap on the requested side should return False. |
| Keras | 3.0.0 to 3.9.0 | 482 | Passed after tuning. Scalar tile repeats should reach the backend as a tuple. |

Dask and Keras were new to the Forgepad benchmark. The first frozen build, including the NLTK change, left both functions unchanged (0/2). Only then did we add model-guided sequence edits. One handles an explicit sentinel in place of appending an empty slice in a loop fallback. The other wraps a named integer argument before forwarding it by keyword. Retests are development results. All four tasks are now known examples. Prior exposure during model training is unknown. The small samples cannot establish a general success rate.

The harness checks SHA-256 digests and stages filtered package snapshots. Both focused tests fail on each older release and pass on the later release in WASI. The local model receives the task, file and function with at most two attempts. A separate test checks any proposal that passes the visible test. No automatic fault localization or full upstream suites are included.

NLTK skips package startup. The mypy fixture substitutes import-only node types. For Dask and Keras the harness extracts the original function verbatim and replaces surrounding imports with minimal scaffolding. Keras records backend arguments without running PyTorch. Staged files include these substitutes. The first harness used a literal newline escape in the extracted modules, so both controls failed before repair. The corrected harness reran the controls before scoring.

Run `python graph_check.py --controls-only` for release checks or `python graph_check.py` for local Ollama. Add `--project nltk` to select one or `--cache DIRECTORY` to use existing wheels. A missed repair produces a nonzero exit status. Hosted CI runs the controls only.

# Forgepad 0.10.17 preview

## Historical regressions in three larger Python packages

| Project | Releases | Older snapshot files | Qwen2.5-Coder 0.5B result |
| --- | --- | ---: | --- |
| ansible-core | 2.13.0 to 2.18.0 | 372 | Unchanged with 0.10.16, passed after tuning. Remove a leading prefix once and keep the later substitution. |
| IPython | 7.16.0 to 8.34.0 | 212 | Unchanged with 0.10.16, passed after tuning. Trim trailing whitespace without losing the last character of a header. |
| Moto | 4.0.0 to 5.0.0 | 628 | Passed after the SDK freeze. Return an empty dictionary for JSON without either API marker. |

The [previous SDK](https://github.com/vardhankorada25/Forgepad/commit/d724c795206aca7825eadc005da80e9803ea3ce6) ran the first two tasks before development. The retry now checks for a single matching expression and asks the local model to select a string operation. Python builds the edit only when that choice agrees with the request. Moto was selected after freezing the SDK. One independent example cannot establish general accuracy or whether a model saw the source during training.

Each older release failed both focused tests and its later release passed both in Python WASI. Each task supplied a file, function and description with up to two attempts. Only a proposal passing the visible test can run the separate assertions. The harness also checks that the fixture stays unchanged. These are filtered package snapshots with simplified imports, excluding Ansible's modules subtree and using stubs for Moto's optional imports. Counts include scaffolding. They measure targeted repair without automatic localization or full upstream test suites.

Run `python lines_check.py --controls-only` to compare pinned releases or `python lines_check.py` for local Ollama repairs. Use `--cache DIRECTORY` for previously downloaded wheels. Hosted CI runs only the controls for these cases.

# Forgepad 0.10.16 preview

## Four historical Python regressions

The local Qwen2.5-Coder 0.5B model ran with a two-attempt limit. The [initial build](https://github.com/vardhankorada25/Forgepad/commit/81f2dfdf3db3e178498f07b6d1cef1a11bb2add4) missed all three development cases. Each earlier snapshot failed both checks and the later release passed both. The SDK saw the file, function and task description. The separate assertions ran only after the proposed patch passed the visible test.

| Project and versions | Files staged on older release | Initial result | After tuning |
| --- | ---: | --- | --- |
| Robot Framework 5.0 to 7.2.2 | 221 | Unchanged | Passed. Mixed-case UTF-8 names preserve text containing lone surrogates. Forced byte output still replaces them. |
| Jedi 0.17.0 to 0.19.2 | 103 | Unchanged | Passed. Cutting before the first line returns an empty string and ordinary cuts still work. |
| Pipenv 2022.12.19 to 2025.0.2 | 692 | Failed separate checks | Passed. None returns False while unsupported values still raise ValueError. |

The SDK now offers a case conversion for one unambiguous comparison and guards for a missing Boolean input or an empty slice. The model chooses from bounded answers. The first uppercase conversion prompt failed on Robot Framework. A direct yes/no question about ignoring case worked.

### Separate evaluation

After tuning, we selected Poetry 1.4.0 to 2.1.1 (169 files staged) for a related case-insensitive Boolean normalization bug. The same SDK passed on the first evaluation using the ordinary model repair path. The bounded edit did not apply to the mix of numeric and alphabetic literals. The checks include mixed case, numeric strings, whitespace, and unsupported words. No repair code changed after selecting Poetry.

This is one selected case, too small to estimate accuracy on other projects. The projects were new to these repair benchmarks. Prior model training exposure is unknown. All four are now development fixtures.

### Reproduction

With Python WASI configured, run `python missing_check.py --controls-only` and `python missing_check.py --model qwen2.5-coder:0.5b`. Use `--project poetry` for the separate evaluation. Use the initial build for the three earlier first-run cases. The harness verifies SHA-256 pins for PyPI wheels and supports `--cache DIR` with distribution-version.whl files.

The tests run selected functions in disposable multi-module snapshots. Startup imports and unused dependencies are stubbed, with real Parso line splitting for Jedi and real Boolean constants for Pipenv. The 1,185 staged Python files include support files and stubs. Only the focused regression checks ran. No full upstream suite, automatic localization or multi-file patch success is implied.

## Forgepad 0.10.15 preview

## Four larger Python fixtures in 0.10.15

| Release pair | Older snapshot | First 0.5B run | 0.5B after tuning |
| --- | ---: | --- | --- |
| openpyxl 3.0.10 â†’ 3.1.5 | 182 files, 816,099 bytes | Unchanged | Passed. A date code at position zero now matches. Escaped and underscore-prefixed codes stay excluded. |
| Docutils 0.19 â†’ 0.22 | 118 files, 1,153,997 bytes | Unchanged | Passed. The remainder of a TeX number retains embedded line breaks. |
| NetworkX 3.2 â†’ 3.5 | 277 files, 3,480,222 bytes | Invalid function replacement | Passed. An edgeless graph returns an empty mapping. |
| FontTools 4.39.0 â†’ 4.58.0 | 277 files, 2,720,230 bytes | Unchanged | Passed. The cache accepts integer keys and still skips longer strings. |

### What was held out

Openpyxl and Docutils guided development of the regex edits. The 0.10.14 baseline scored 0/2 and the revised SDK scored 2/2 on separate assertions. We then froze the SDK before selecting NetworkX and FontTools. These projects were new to Forgepad's repair benchmarks. We cannot establish whether the models encountered them in training.

On the [frozen SDK](https://github.com/vardhankorada25/Forgepad/commit/0ed8a372b7c3a328eb79e665d1cc45f29c2ecdfd), Qwen2.5-Coder 0.5B scored **0/2** on the new projects. With the same tasks, Qwen2.5-Coder 1.5B repaired NetworkX and missed FontTools for **1/2**. After inspecting those failures we added collection guards. The 0.5B rerun scored **2/2**. All four cases are now development cases. The combined 4/4 result does not estimate accuracy on unseen issues.

### How to reproduce

Run the following from the source checkout with Python WASI ready. Use the frozen commit for the first evaluation and the current source for the tuned run.

```sh
python large_check.py --controls-only
python large_check.py --model qwen2.5-coder:0.5b
python large_check.py --model qwen2.5-coder:1.5b --project networkx
python large_check.py --model qwen2.5-coder:1.5b --project fonttools
```

The [harness](large_check.py) checks wheel hashes before use. For offline replay add `--cache PATH` with wheels named `name-version.whl` using the lowercase project names above and `et_xmlfile-2.0.0.whl`. Without a cache it downloads the pinned public wheels before enabling the loopback restriction. Linux CI checks the old and newer releases without Ollama.

The SDK receives a file, symbol and short task. Each local run allows up to two repair attempts. The new paths use syntax and failure evidence to constrain the edit. The model selects a flag, position or type from a short menu and can decline. The benchmark checks visible and separate assertions against both releases in WASI. It checks unchanged surrounding source, function signatures and original files, then runs separate assertions against the proposed change. No proposal is saved.

Counts describe staged Python sources. Only imported modules execute. The harness excludes tests directories, oversized files and sources rejected by workspace filters. It simplifies openpyxl startup and loads the pinned et_xmlfile dependency, skips Docutils utility startup and substitutes NetworkX dispatch, graph-type decorators and cache setup to avoid unavailable dependencies. The graph class, degree histogram and target functions come from the release wheels. These are focused regressions with custom tests. Full upstream suites were not run.

## Multi-module Python repairs in 0.10.14

| Historical release pair | Staged older package | 0.10.13 | 0.10.14 on separate checks |
| --- | ---: | --- | --- |
| Click 8.1.0 â†’ 8.3.0 | 16 modules, 287,412 bytes | No change | Passed. Stop scanning when the nearest option is found. |
| Packaging 23.0 â†’ 25.0 | 13 modules, 120,299 bytes | Invalid replacement | Passed. Check for remaining input after parsing a marker. |

Local Qwen2.5-Coder 0.5B with up to two proposals per case went from 0/2 to 2/2. These two cases guided development. They measure assisted repair with a supplied file, function and issue description. The SDK constructs a narrow edit from the syntax tree and assertion failure. The model can approve that candidate for testing or abstain. It initially declined the parser edit. Showing the failing assertion, original code and existing end check convention helped it choose the fix. This small result cannot predict performance on unseen projects.

[package_check.py](package_check.py) verifies four wheel hashes. Tests import the package modules together in Python WASI, without installing the libraries on the host. Click uses a command context with actual option parsing. Packaging calls Marker through the public API. Both visible and separate tests must fail for the expected reason on the older release and pass on the newer one. Only the visible suite is staged for debugging. The harness verifies the original files, function signature and surrounding source, then runs the proposed change with separate assertions in a fresh guest. No proposal is applied.

The fixtures include direct Python modules under each package, excluding subpackages and data files. To meet snapshot size and secret-filter limits, Click core is regenerated with empty docstrings and a parser comment is reworded. Packaging identifiers ending in lowercase token are rewritten with the suffix lexeme across the fixture. The same preprocessing applies to both versions. The regressions use original logic and custom tests. Full upstream suites were not run.

Run with the Python WASI runtime ready and the local model installed.

```sh
python package_check.py --controls-only
python package_check.py --model qwen2.5-coder:0.5b
```

Use `--cache PATH` with wheels named `click-8.1.0.whl`, `click-8.3.0.whl`, `packaging-23.0.whl` and `packaging-25.0.whl` for offline input. Otherwise the harness fetches the pinned wheels from PyPI before restricting host Python connections to loopback. Linux CI runs only the release controls.

## Local repair of functions in larger Python modules

| Project and release pair | Original file size | Baseline | Revised result on separate tests |
| --- | ---: | --- | --- |
| Django 4.2 to 4.2.23 | 20,591 bytes | Invalid function replacement | Passed. Converted IPv4Address instances to text before validation. Malformed addresses still raised ValidationError. |
| Babel 2.12.1 to 2.17.0 | 42,619 bytes | Exhausted attempts | Passed. Raised ValueError before parsing a missing or empty locale. Kept valid scripts, territories and modifiers. |
| Black 23.1.0 to 24.10.0 | 24,864 bytes | Unchanged function | Passed. Rejected comments on ellipsis bodies while accepting whitespace. |

The 0.10.12 baseline scored 0/3. The revised SDK scored 3/3 on the same development cases. The first input guard also missed Babel because the assignment reuses its argument. The revised check recognizes a direct method call on the right side of that assignment. All three cases were used during tuning. These results do not estimate success on unseen issues.

Each run uses two attempts at most with local Qwen2.5-Coder 0.5B. The SDK receives the full original module as the edit target. The model selects a bounded change or abstains. For Django and Babel, source analysis supplies the guard and the model decides whether to use it. For Black, the model selects a policy for whitespace. These are assisted repairs. The newer code and separate assertions stay outside the model prompt.

The harness verifies the hashes of both wheels per project. Both assertion sets must fail on the old implementation and pass on the new one. The custom validator requires an unchanged function signature and identical surrounding source. It runs the selected function in Python WASI with minimal substitutes for Django's validation exception and translation helpers and Black's syntax tree objects. It checks that no proposed changes were saved. These are focused behavior checks. Full upstream suites and dependency integrations remain untested.

With Python WASI set up and the local model installed, run the following from the checkout.

    python module_check.py
    python module_check.py --controls-only
    python module_check.py --cache DIRECTORY --project babel

The cache accepts the six pinned wheels named package-version.whl using lowercase names. Without a cache the harness downloads the pinned wheels from PyPI before restricting network access to loopback for the repair phase.

# Forgepad 0.10.12 preview

## Class-qualified Python lookups on larger packages

| Wheel (Python files staged) | Location before | Location after | Answer + location before | Answer + location after |
| --- | --- | --- | --- | --- |
| Django 4.2.23 (871) | 0/6 | 6/6 | 0/3 | 3/3 |
| Sphinx 8.2.3 (207) | 1/6 | 6/6 | 0/3 | 3/3 |
| SymPy 1.14.0 (1,532) | 1/6 | 6/6 | 0/3 | 3/3 |
| Total (2,610) | 2/18 | 18/18 | 0/9 | 9/9 |

Each project has three bare Class.method lookups and three questions asking for the first parameter after self. A hit requires the exact file and method definition line, checked against the parsed source. The nine questions also require the exact identifier after stripping whitespace and surrounding backticks. The model was local Qwen2.5-Coder 0.5B in both runs. The comparison measures the combined effect of retrieval, signature extraction and constrained generation. A wrong location fails even when the model guesses the name correctly.

The nine correct names were measured before adding the final declaration-order check. On four additional development questions using only the Django base cache, mail message and paginator files, the model scored 2/4. It missed the parameter before timeout in BaseCache.set and the absence of a parameter after version in BaseCache.delete. It correctly answered after filename in EmailMessage.attach and after number in Paginator.get_elided_page_range. Replaying with deterministic verification scored 4/4. The final SDK can correct model output, so rerunning the benchmark measures the combined system.

For example, Paginator.page previously led to the sitemap module. The new result points to django/core/paginator.py line 70 and the model answered number. The final pair of identifiers in a dotted reference now selects the class and method before the model sees the signature.

These are targeted development cases with one repeated question format. They do not measure general coding or repair accuracy. Each wheel was staged separately, without imports or execution. The usual path, size and sensitive content filters apply. No upstream package test suites ran in this check.

### Reproduce locally

Download the three universal wheels from PyPI and place copies in a cache directory using the filenames django-4.2.23.whl, sphinx-8.2.3.whl and sympy-1.14.0.whl. The script checks pinned SHA-256 digests. With native Ollama and the model already installed, run the following from the checkout.

    python qualified_check.py --cache DIRECTORY --model qwen2.5-coder:0.5b

Omit --model for lookup only. Use --project sympy for one package. To compare with 0.10.11, copy the same script into that checkout and run the same command. Large directories can take several minutes on Windows.

# Forgepad 0.10.11 preview

## Empty pairs, duplicate output and hidden names

Run `python empty_check.py` with local Qwen2.5-Coder 0.5B and Python WASI. Use `--controls-only` to compare the releases or `--cache DIRECTORY` for six hash-checked package-version.whl files. Both visible and separate assertions failed on each older function and passed on each newer function.

| Historical case | Initial result | Revised local selection |
| --- | --- | --- |
| PyDash zip_object 7.0.0 to 8.0.5 | Unchanged | Supply empty columns when unpacking an empty result. Separate checks included one-shot iterators, explicit values and malformed rows. |
| pathvalidate findall_to_str 2.5.2 to 3.3.1 | Unchanged | Deduplicate rendered strings in encounter order. The tests allow different ordering and include unhashable values. |
| PyParsing _visible_exprs 3.0.9 to 3.2.3 | Both 0.5B and 1.5B returned unchanged code | Retain the type exclusion while keeping named expressions visible. Separate checks included repeated elements, result names and markers. |

The initial two cases went from 0/2 to 2/2 with the same assertions. PyParsing started as a separate check. Its initial helper triggered secret filtering, so the fixture now uses nested classes. Both models missed the corrected case. The first constrained prompt abstained. Including the current exclusion expression and observed failure led to a passing choice. All three cases informed development and each final repair passed on the first tested candidate in its replay.

The SDK now recognizes leading ellipsis overload stubs and preserves them during scoped edits. The benchmark extracts the implementation and uses small stand-ins for dependencies. It scores behavior on selected functions. Full projects and independent model accuracy remain unverified. Local Qwen selects a bounded candidate or declines, and the sandbox checks a proposed edit before review.

# Forgepad 0.10.10 preview

## Return values and URL encoding

Run `python return_check.py` with Python WASI and local Qwen2.5-Coder 0.5B. Use `--controls-only` to skip generation or `--cache DIRECTORY` for eight SHA-256 checked package-version.whl files. The runner checks that the older function fails both sets of assertions and the newer one passes both before scoring.

| Extracted function | Versions | 0.10.9 | 0.10.10 first candidate |
| --- | --- | --- | --- |
| Mistune escape_url | 3.0.0 to 3.1.3 | Rejected | A rule removed redundant HTML escaping when it explained the complete assertion difference. Checks included entities, Unicode and percent escapes. |
| pytest search_pypath | 7.4.0 to 8.4.1 | Rejected | Qwen chose to return None on both lookup failures. Checks covered exceptions, namespace and absent origins, modules and packages. |
| Click add_completion_class | 8.1.3 to 8.2.1 | Unmeasured | Qwen generated a working class return and preserved alias registration. |
| Babel get_era_names | 2.12.1 to 2.17.0 | Unmeasured | Qwen selected a locale fallback that also passed checks for explicit locale and width. |

The two development cases improved from 0/2 to 2/2. Click and Babel were additional checks with no case-specific changes. Babel resembles an earlier locale exercise. All four passed separate assertions hidden from the repair prompt. One fix was deterministic, two were constrained selections and one was model-generated code.

These are selected historical behavior changes, including decorator support, with small helper substitutes and author-written tests. They measure function behavior only. The original signatures stay in place, so annotations may still disagree with the new returns. Full upstream suites, static types and broad model accuracy remain unverified.

# Forgepad 0.10.9 preview

## Object attributes, path conversion and URL keys

Run `python protocol_check.py` with Python WASI and local Qwen2.5-Coder 0.5B. Add `--controls-only` to compare the upstream versions without a model or `--cache DIRECTORY` for six SHA-256 checked wheels named package-version.whl.

| Function and versions | 0.10.8 | 0.10.9 |
| --- | --- | --- |
| Starlette get_name, 0.27.0 to 0.47.2 | Unchanged reply rejected | Qwen chose fallback only for a missing name. A separate check preserved an empty name. |
| pytest absolutepath, 7.4.0 to 8.4.1 | Passed | Existing Qwen path conversion still passed when display text differed from the filesystem path. |
| HTTPX get_environment_proxies, 0.24.1 to 0.28.1 | Unchanged reply rejected | A deterministic edit kept an explicit URL intact after the assertion showed an extra wildcard prefix. |

The baseline ran the first pair together and HTTPX separately. The revised run passed all three on the first candidate. Only Starlette required a new model selection. The pytest check was already passing. Treat 3/3 as a development regression result. These tests cannot estimate general model accuracy.

Both visible and held-out assertions failed on each older function and passed on the corresponding newer function. Only the visible assertions were available to the repair loop. Each candidate ran in a disposable WASI snapshot and the harness checked that the source and tests stayed unchanged. These are extracted functions with small callable and path fixtures and a simulated proxy mapping. No real proxy settings or upstream package installations were needed.

## 0.10.8 preview

### Width limits, directory creation and markup

| Extracted function | Before the targeted change | First candidate after the change |
| --- | --- | --- |
| Rich set_cell_size, 12.0.0 to 14.1.0 | 0.10.7 returned no change | Qwen2.5-Coder 0.5B selected the negative side of a zero boundary. |
| pytest try_makedirs, 7.4.0 to 8.4.1 | 0.10.7 rejected a reply that failed the function contract | A rule extended the existing errno comparison and preserved the re-raise. |
| Rich escape, same releases | A separate trial after the first two changes rejected unchanged replies from 0.5B and 1.5B | A rule doubled a single trailing delimiter after matching the observed assertion. |

Run `python guard_check.py --group development` for the first two functions and `python guard_check.py --group markup` for the third. Use local Ollama and the Python WASI runtime. Add `--controls-only` to omit generation or `--cache DIRECTORY` to supply the four pinned package-version.whl files. The harness checks the wheel digests before extracting the functions.

The first pair improved from 0/2 to 2/2 together. The initial width prompt still failed. Asking for the sign alone worked. The markup trial scored 0/1 before tuning and 1/1 on replay. All three cases informed implementation. These results measure development regressions and cannot estimate performance on unseen projects or raw model accuracy.

For each case both visible and held-out tests failed on the older function and passed on the newer function. The SDK saw only the visible tests. Each successful proposal passed both sets in separate disposable WASI snapshots, leaving the source unchanged. The width fixture counts ASCII as one cell and the tested wide character as two. It stops stalled searches after 40 measurements. The directory fixture simulates filesystem errors. The markup fixture uses the extracted regular expression and helper. No full package suites were run.

## 0.10.7 preview

### Container inputs, call defaults and cache paths

Run `python argument_check.py --group development` and `python argument_check.py --group transfer` with Python WASI and Qwen2.5-Coder 0.5B. Use `--controls-only` for upstream comparisons or `--cache DIRECTORY` with six pinned wheels named package-version.whl. The old functions failed both test sets and their newer counterparts passed both. Only the visible tests were available during repair.

| Extracted function | Baseline | Revised first candidate |
| --- | --- | --- |
| attrs optional, 22.2.0 to 25.3.0 | Reply rejected | A rule matched the non-callable tuple error and extended a list guard. |
| Babel get_date_format, 2.12.1 to 2.17.0 | Reply rejected | Qwen selected the policy covering None and empty text. |
| Black get_cache_dir, 23.1.0 to 24.10.0 | Reply rejected, including an optional larger-model retry | A rule moved the version component after the path override. |
| Babel get_day_names, same releases | Reserved for transfer | Qwen chose a passing fallback on its first attempt. |

The first two baseline cases ran together and Black ran separately. The revised development run passed 3/3. A separate 1/1 transfer run used a second function from the same Babel module, so it tests a related pattern within one package. These four checks measure a combination of model choices and deterministic edits. They cannot establish general model accuracy.

Tests run extracted functions in read-only snapshots. Small substitutes stand in for validator composition, locale data, directory lookup and environment variables. The Black fixture uses an in-memory mapping and a pure path, leaving real cache settings untouched. All proposals stayed in memory. Full upstream test suites were outside this evaluation.

## 0.10.6 preview

## Cached counts, tag separators and configured defaults

Run `python fallback_value_check.py` with WASI and local Qwen2.5-Coder 0.5B. Use `--controls-only` for the release comparisons alone or `--cache DIRECTORY` with the six pinned name-version.whl files. The harness extracts individual functions from hash-checked wheels and tests read-only snapshots. It supplies a cached object for PyDash and a settings class for Django. No framework boot or full-project test is implied.

| Function and versions | Before | Revised first candidate |
| --- | --- | --- |
| PyDash getargcount 7.0.0 to 8.0.5 | Unchanged | Model chose None-only fallback. A zero count survives. |
| packaging _normalize_string 23.0 to 25.0 | Unchanged | Model chose spaces. Repeated spaces and tabs are distinguished. |
| Django trans_null.get_language_from_request 4.2 to 4.2.23 | Failed | Rule used the explicitly requested configuration attribute. Changing the locale changes the result. |

Both visible and separate assertions failed on each older function and passed on its newer counterpart. The first two baseline checks ran together and Django ran separately. All three passed in one revised run without larger-model retry. These cases guided development. The separate assertions stay out of the repair prompt, but this small replay cannot estimate general model accuracy. No proposed edit was written to the fixture.

## 0.10.5 preview

## Arithmetic, delimiters and return values

Run `python predicate_check.py --group development` with Python WASI and local Qwen2.5-Coder 0.5B. For the fourth case, run `python predicate_check.py --group transfer` and repeat with `--retry-larger-local` after installing both models. Use `--controls-only` to skip inference or `--cache DIRECTORY` with the eight name-version.whl files pinned in the harness. The original and newer functions failed and passed respectively on both visible and separate held-out assertions. Checks used extracted Python functions in read-only snapshots with a numeric type helper for PyDash. No candidate was saved.

| Historical function | Initial result | Revised result |
| --- | --- | --- |
| PyDash call_math_operator 7.0.0 to 8.0.5 | Unchanged | 0.5B chose the missing-value policy for both guards. Zeroes in either position survived. |
| sqlparse remove_quotes 0.4.2 to 0.5.3 | Unchanged | A membership rule added backticks and preserved unmatched quotes. |
| Mistune _is_loose_list 3.0.0 to 3.1.3 | Model passed | A boolean fallthrough rule passed with empty inputs, paragraphs and blank lines. |
| python-slugify add_uppercase_char 6.1.2 to 8.0.4 | 0.5B returned unchanged code | 1.5B passed alone and via the new local retry. The returned list retained its identity and covered every mapping. |

The three development cases improved from 1/3 to 3/3. On the initial transfer check, 0.5B missed the fourth case. We then added the optional model handoff and replayed that case using the same two-attempt limit. The 4/4 total combines separate runs after development. Only two final proposals used inference. These results cannot establish independent model accuracy or whole-project compatibility.

## Offline installation gate

The workflow builds a wheel before offline installation. A separate Linux container starts with networking disabled, a read-only root filesystem and temporary scratch space. `isolation_check.py` uses a fixed simulated generation, the arithmetic validator and separate interpreter processes for repair and undo. Local model tests run separately. A physical cold boot with disconnected Windows networking and the final release freeze remain outstanding.

# Forgepad 0.10.4 preview

## Function metadata and path protocols

Run `python metadata_check.py` with local Qwen2.5-Coder 0.5B and Python WASI. Use `--controls-only` to skip inference. For offline fixture reuse, supply `--cache DIRECTORY` containing the six name-version.whl files pinned by SHA-256 in the script. Old functions failed and newer functions passed both assertion groups. The harness extracts functions, supplies minimal imports and uses a separate test snapshot to evaluate each proposal. No proposed changes were saved.

| Published functions | Baseline | Revised first candidate |
| --- | --- | --- |
| Boltons copy_function 21.0.0 to 25.0.0 | Unchanged | Model selected `__kwdefaults__` and preserved mixed defaults and dictionary behavior |
| Pathspec normalize_file 0.11.0 to 0.12.1 | Invalid signature | Model chose an OS path conversion that passed custom path objects, separators, strings and invalid input |
| more-itertools split_after 9.0.0 to 10.7.0 | Existing guard passed | Existing guard passed again |

The first two are new regression cases in previously studied projects. The third is a repeat control. These are guided, function-level development scores. The model chose from bounded alternatives built after inspecting the failures. The results cannot predict general repair accuracy or whole-package compatibility.

## Local readiness

Run `python local_validation.py` and `python retrieval_check.py`. The new queries cover 41 Python files across the three newer wheels. Top-three file retrieval scored 10/12. First-definition matches improved from 8/12 to 9/12 after adding an iterator synonym. The Boltons source triggered credential screening and two more-itertools queries targeted a module above the 100 KB read limit. All three count as misses. The earlier set scored 11/12 and 8/12 respectively.

Both Ollama models reported completion support and a 32768-token model context. This describes model metadata, not the active generation window. A synthetic 200-event history reopened with the same bounded eight-entry summary, token totals and full history. [Earlier CI](https://github.com/vardhankorada25/Forgepad/actions/runs/50971757651) covered Linux and a disposable Windows credential with simulated HTTP. External billing remains excluded.

# Forgepad 0.10.3 preview

## Input handling and local generation limits

Run `python boundary_check.py` with Qwen2.5-Coder 0.5B and Python WASI. Use `--controls-only` to omit inference. The harness checks six pinned wheel hashes, extracts individual functions using the AST and supplies minimal dependencies. It gives Forgepad two attempts per case. Separate assertions run against the proposed source outside the repair workspace. The old and new functions respectively failed and passed both test groups.

| Function | Versions | Result on final replay |
| --- | --- | --- |
| Requests super_len | 2.31.0 to 2.32.5 | Model chose UTF-8 for a text-only conversion. Checked multibyte characters, bytes and stream position with the urllib3 2.x configuration. |
| idna decode | 3.3 to 3.10 | A rule normalized memoryview to bytes before the existing decoder. Checked slices, invalid ASCII and trailing dots with a stub label handler. |
| Flask find_app_by_string | 2.3.0 to 3.0.3 | A rule filtered unnamed AST keyword entries. Checked explicit arguments and invalid literals with a stub factory. |

The baseline returned two unchanged functions and one rejected signature. The first revision passed 2/3. After removing incompatible memoryview alternatives, all three passed on their first candidate in one run. These cases were used during tuning. Only one final proposal used inference. This is a function-level development replay, not an independent estimate of model accuracy.

Run `python local_limit_check.py` with local Ollama. One request completed and the next raised PermissionError without another socket connection. This covers local exhaustion. The 73% local progress view counts this alongside prior repeated timing and recovery tests. The original 64% view still requires live vendor quota evidence. No vendor account was used.

# Forgepad 0.10.2 preview

## Historical fallback bugs

Run `python fallback_check.py` with the Python WASI runtime and local Qwen2.5-Coder 0.5B. Use `--controls-only` to skip repair. The harness verifies pinned wheel hashes, extracts individual functions, normalizes source through the AST and supplies test doubles. Each older version failed both groups of regression checks and each newer version passed both. Only the visible checks go into the disposable repair workspace. No patch is applied.

| Package | Releases compared | Behavior | Successful proposal |
| --- | --- | --- | --- |
| Click | 8.1.0 to 8.1.8 | Handle a missing stream and retain caching | Named assignment guard rule |
| tqdm | 4.60.0 to 4.67.1 | Return an unpackable pair on missing terminal imports | Existing tuple fallback rule |
| urllib3 | 2.0.0 to 2.2.3 | Accept x-gzip and preserve other decoder choices | Model selected gzip from three names. Forgepad constructed the edit. |

With a two-attempt cap the baseline passed 0/3. After tuning, two rules passed and the decoder selection failed. The revised decoder prompt passed on its first candidate in a separate rerun. The combined 3/3 reflects development replays on these functions. The model was given the alias mapping in the request. This does not measure independent model accuracy or full package compatibility.

## Retrieval and throttling

Run `python retrieval_check.py` to search Python files from the newer wheels without executing package code. On 12 authored questions, the target file ranked in the top three 11 times. The first definition matched 8 times. Misses were secho, getchar, resolve_command and _get_decoder. These are the same three projects used above.

Three loopback HTTP checks passed for recovery after a 429, repeated 429 responses and excessive retry delays. External account quotas remain untested.

# Forgepad 0.10.1 preview

## Function candidates and automatic repair replay

The live script fixture identified the declaration of the direct call in all four failing JS, TS, Ruby and Lua cases. A passing JavaScript control produced no finding. Each fixture is small and synthetic. The candidate is a static hint derived from the failed check. There is no root-cause guarantee.

On a repeat of `python historical_check.py` all four extracted historical functions passed the visible and held-out checks. Qwen2.5-Coder 1.5B supplied the Click patch. The other accepted patches used conversion error handling for Jinja2, URL quoting for Werkzeug and a precision floor for Humanize. These are development replays on known cases. Do not interpret the combined result as model accuracy.

### Pygments package repair

`python palette_check.py` selects Terminal256Formatter._build_color_table from the pinned 2.19.2 package. The local model exhausted its two attempts. A subsequent guided experiment with `python palette_check.py --explicit` supplied the two desired loop sizes, 216 and 24. The new deterministic rule produced one candidate. It passed the visible method test and both package checks after insertion into an in-memory copy of the original library. No model credit is assigned to this guided repair.

The public formatter test checks the palette length and grayscale endpoints. A separate test compares the entire color cube and grayscale ramp. Both failed on 2.19.2 and passed on 2.20.0 before repair. Only these focused checks ran. The method was selected by the benchmark and normalized with the Python AST. The package tests ran inside WASI. Use the same offline wheel cache as release_check.py.

The local Python repair rule requires an explicit instruction like `Use zero-based loop sizes 2 and 6`, two direct loops over literal ranges and a matching actual versus expected size difference. It limits each change in iteration count to four and still requires validation and review. A matching size alone does not establish correctness.

## Published regressions in five projects

Each failing release reproduced a documented behavior and its upstream fix passed the same test. No mutations, AI inference or proposed fixes were used. The tests are short independent reproductions, one per project.

| Project and upstream report | Affected â†’ fixed | Files in each snapshot | Behavior checked |
| --- | --- | --- | --- |
| [Pygments](https://pygments.org/docs/changelog/#version-2-20-0) | 2.19.2 â†’ 2.20.0 | 338 â†’ 339 | Terminal palette had 254 entries instead of 256 |
| [Python-Markdown #1528](https://github.com/Python-Markdown/markdown/issues/1528) | 3.8 â†’ 3.8.1 | 33 | Code span containing a closing tag lost its content |
| [SQLParse #826](https://github.com/andialbrecht/sqlparse/issues/826) | 0.5.4 â†’ 0.5.5 | 21 | Transaction block collapsed four statements into one |
| [attrs #1427](https://github.com/python-attrs/attrs/issues/1427) | 25.3.0 â†’ 25.4.0 | 19 | Initialization hook saw the default instead of the supplied value |
| [Day.js #3015](https://github.com/iamkun/dayjs/issues/3015) | 1.11.20 â†’ 1.11.21 | 1 JS bundle | Unsupported year token formatted as a time zone |

Run `python release_check.py` with Python WASI and QuickJS installed. The benchmark fetches public fixtures from PyPI and npm. For offline use, pass `--cache DIRECTORY` containing the exact pinned wheels named `name-version.whl` in lowercase and the two minified bundles named `dayjs-version.js`. SHA-256 pins cover each wheel and each JavaScript bundle.

The Python benchmark passes all Python files in each pinned wheel directly to the WASI test harness. This lets it exercise library files outside the interactive scanner's size and sensitive-text limits. Those limits remain in place for user projects. The file counts describe available code, not executed coverage. Importing packages during test setup initially crowded out useful trace entries, so the final tests import them before tracing. Top-ranked functions included public entry points and constructors. Detection reproduced the failures but did not reliably pinpoint the faulty lines. Day.js used the SDK script scanner and one named test.

The mixed script fixture detected one failing module per language and a passing JavaScript control. The eight bundled example suites passed 66 checks. Those are separate from the five release comparisons.

## Cross-file detection on three fresh packages

The detector ranked the injected fault first in 3/3 cases on the first completed scan of each mutation. All three original package snapshots passed without findings. No file, symbol, repair task or model was supplied to detection. The benchmark checked the first candidate against the known mutation before requesting a repair.

| Package | Python files | First finding | Evidence | Local repair |
| --- | ---: | --- | --- | --- |
| Packaging 24.2 | 12 | packaging/utils.py, canonicalize_name | Incorrect casing, assertion | Model pass |
| Tomli 2.2.1 | 4 | tomli/_parser.py, parse_literal_str | Undefined slice bound, traceback | Model pass |
| PyHumps 3.8.0 | 2 | humps/main.py, dekebabize | Wrong separator, assertion | Model pass |

Run `python detection_check.py --repair` with Python WASI and local Qwen2.5-Coder 1.5B. The harness uses hash-pinned wheels, excludes four Packaging files and runs two visible tests per package. After detection, a short task describes the intended behavior. Each repair gets up to two attempts. A separate assertion must pass on the original, fail on the mutation and pass on the proposal. The benchmark checks that fixture files remain unchanged.

These are three small, deliberately injected faults in real package code. They are new to this benchmark. They do not measure accuracy on unmodified upstream issues, projects without tests or large repositories. Detection needs tests that exercise the bug. A high rank alone cannot establish the cause.

## Multi-file package checks

| Package | Python files | Injected change | First 1.5B run | Follow-up |
| --- | ---: | --- | --- | --- |
| Toolz 1.0.0 | 27 | Incorrect starting offset in take_nth | Model pass | Checked public and curried APIs |
| Boltons 24.0.0 | 27 | Wrong pairwise group size | Unchanged | Model choice exhausted its budget, then explicit adjacent group size rule passed |
| pytimeparse 1.1.8 | 4 | Reversed fractional time condition | Delimiter rule pass | 50 active hidden tests including 49 upstream tests |

The first run passed 2/3. All three passed across development runs, one through model generation and two through rules. The pytimeparse mutation also appears below. Each task named the target file and function. These were filtered Python package snapshots with one injected fault, not full repository suites or autonomous localization tests. Three Boltons modules were excluded. Toolz and Boltons each used one visible test and one hidden method with three assertions. Boltons included an OrderedMultiDict consumer.

With multi_check.py, the original passed both suites and the mutation failed both with an assertion for each package. The local SDK ran up to two attempts in Python WASI and the benchmark verified the fixture remained unchanged. Only the visible suite guided repairs.

## Development replays on the six earlier cases

| Package | Qwen2.5-Coder 1.5B | Qwen2.5-Coder 0.5B |
| --- | --- | --- |
| textdistance | Model pass | Budget exhausted |
| tabulate | Padding rule | Padding rule |
| pytimeparse | Delimiter rule | Delimiter rule |
| python-slugify | Model line selection | Model line selection |
| urllib3 | Model pass | Unchanged |
| platformdirs | Model pass | Model pass |

Before the casing refinement, the smaller model passed 3/6 in a single run. The original scores below were 3/6 and 1/6. After changes, the combined development results were 6/6 and 4/6. Excluding rule-based fixes, model-generated or model-selected passes were 4/6 and 2/6. Both models initially exhausted the budget on slugify before we narrowed the choices to the location of the capitalization edit. The smaller model returned unchanged textdistance code and then failed the range-choice replay. Each replay had its own two-attempt budget. These results combine separate runs during tuning and cannot estimate accuracy on new projects.

## First run on six additional packages

The two local Qwen2.5-Coder models used identical tasks and a two-attempt limit. We fixed the inputs in fresh_check.py before inference and kept every case in the denominator. The repair code was unchanged from 39c3179. No training or tuning on these six cases took place. They are new to our published repair benchmarks. We cannot establish whether a model saw the upstream source during training.

| Package | Injected bug | 1.5B | 0.5B |
| --- | --- | --- | --- |
| textdistance 4.6.3 | Windows one element too long | Model pass | Unchanged |
| tabulate 0.9.0 | Center separator too wide | Unchanged | Unchanged |
| pytimeparse 1.1.8 | Reversed fractional time condition | Budget exhausted | Budget exhausted |
| python-slugify 8.0.4 | Capitalized entire transliteration | Unchanged | Unchanged |
| urllib3 2.2.3 | Incorrect encoding of double quotes | Model pass | Unchanged |
| platformdirs 3.11.0 | Wrong downloads directory | Model pass | Model pass |

**1.5B passed 3/6. 0.5B passed 1/6.** These are single-run results on extracted functions with authored defects. They do not estimate reliability on whole repositories or naturally occurring issues. The platformdirs case used an in-memory profile and POSIX path operations. Every original passed both test groups and every mutation failed both. Only visible assertions entered the repair fixture. A fresh WASI guest checked successful proposals against separate assertions. No repair was applied. Unchanged means a structurally unchanged answer was rejected. No successful case used a rule-based fallback.

To repeat the comparison, see [the commands in README](README.md#measure-local-repairs). The two local Ollama model IDs began with d7372fd82851 and 4ff64a7f502a respectively. Python socket access was restricted to the local Ollama endpoint during scoring.

## Local readiness and recovery

* The dependency check passed for cases, WASI Python, JavaScript, Lua, TypeScript and Ruby. It checks file hashes and the local model listing. It cannot verify disconnected startup.
* The rebuilt wheel passed three independent calculator proposals with Qwen 1.5B and keep_alive=0. Median time was 11.75 seconds during concurrent benchmark activity. The loopback-restricted repair, save, reopen and undo check passed in 14.88 seconds.
* On Windows we used local builds of versions 0.4 through 0.9 to create six disposable projects and backups. Version 0.10 read the original databases and restored all six archives in separate locations. All twelve paths preserved the note, history entry and saved content, and could undo the edit.
* The local suite passed 113 tests with seven optional skips. [Code CI](https://github.com/vardhankorada25/Forgepad/actions/runs/50813117031) covers Windows, Linux, macOS and integration checks.

## Five-project Python repair benchmark

The first evaluation used Qwen2.5-Coder 1.5B on five tasks fixed before the run. The model had up to two attempts per task. Each case uses a function from a hash-checked PyPI wheel with one deliberately injected error. The harness removes docstrings and normalizes syntax. Flask uses an in-memory environment mapping. The other cases use only the function and any required imports. These are small, authored tasks. Some of the packages had appeared in earlier execution checks.

The unmodified functions passed both visible and held-out checks. Every injected error failed both. Only the selected broken function, task and visible failure enter the repair workflow. A fresh WASI guest scores the proposed function against the hidden assertions. The fixture is never saved. The rerun reused the validated controls, task text, model and two-attempt limit.

| Package | Injected error | Initial evaluation | Development rerun |
| --- | --- | --- | --- |
| Requests 2.32.5 | Included the end position when slicing | Model pass | Model pass |
| Flask 3.0.3 | Removed case normalization | Extra import rejected | Model pass with redundant import removed |
| Pygments 2.19.2 | Joined two membership tests incorrectly | Unchanged | Membership rule pass |
| idna 3.10 | Packed start at the wrong offset | No progress | No progress |
| python-dotenv 1.1.1 | Combined regex flags incorrectly | Rejected response | Model bit selection pass |

The initial result was **1/5**. The development rerun scored **4/5** with two function replies, one constrained model selection and one rule-based repair. A Flask retry dropped an extra plain import before validating the function against the original signature. No import was added to the source.

A separate follow-up on idna passed the visible and held-out checks. The model had added redundant parentheses. Forgepad now rejects structurally identical Python replies and can try an explicit bit width from the task. This last repair was rule-generated. The first follow-up reran idna alone.

### Packaged SDK replay

A subsequent run imported the 0.10.0 wheel built from [57c490e](https://github.com/vardhankorada25/Forgepad/commit/57c490e5f5537ef107a56382f088e97bea675da3) and passed **5/5** together using the same cached fixtures and validated controls. Requests and Flask passed with model-generated functions. Qwen selected the flag operator for python-dotenv. Pygments and idna passed with the membership and explicit-width rules respectively. This is regression coverage after development on these tasks. Keep the initial **1/5** as the independent baseline for this set.

[All four hosted jobs](https://github.com/vardhankorada25/Forgepad/actions/runs/50809727124) passed for that code. Local process-restricted startup, repair, reopen and rollback passed in 9.25 seconds. The laptop and Ollama service stayed online. A physically disconnected cold boot remains unverified.

The first evaluation measured previously unused tasks. The misses informed the retry design, so the second score is a development result. Neither score estimates whole-repository repair accuracy. The model weights stayed unchanged.

Run `python holdout_check.py --controls-only` for the controls, or `python holdout_check.py` for local evaluation. By default this downloads the five public wheels without installing them. For offline replay use `--cache DIR` with files named exactly as below. Use the pinned [WASI runtime](WASI.md) and install the model in advance. A nonzero exit means a failure or incomplete run.

```text
requests-2.32.5.whl
flask-3.0.3.whl
pygments-2.19.2.whl
idna-3.10.whl
python-dotenv-1.1.1.whl
```

## Historical release checks

Each pair uses a selected top-level function extracted from two pinned wheels. The harness removes docstrings and normalizes source with the Python AST. Small shims supply Click argument metadata and Werkzeug query iteration. Inputs cover only the selected behavior. Each older function must fail both groups of custom assertions, and the newer function must pass both. The repair prompt receives the symbol, task and visible failure. The separate test group is only used to score a passing proposal. Neither the newer function nor the separate test group goes into the model context. No fixture files may change during repair.

| Package | Older | Newer | Behavior |
| --- | --- | --- | --- |
| Click | 8.1.0 | 8.1.8 | Missing arguments in shell completion |
| Jinja2 | 3.1.0 | 3.1.6 | Overflow in integer conversion |
| Werkzeug | 2.3.0 | 2.3.8 | Literal plus signs in URL queries |
| Humanize | 4.9.0 | 4.12.3 | Low precision in metric formatting |

Run `python historical_check.py --controls-only` to check the releases and `python historical_check.py` for the two-attempt local development benchmark. Supply `--cache DIR` with the eight wheels named package-version.whl for offline replay. Wheel hashes are checked before extraction. These are historical function-level regressions selected by the developer. They do not measure full-project debugging accuracy.

### Observed results

Qwen2.5-Coder 1.5B passed both groups on Click on its first attempt. The initial run passed 1/4. Retrying with a revised prompt alone still passed 1/4. Werkzeug proposed an incompatible function signature. Humanize and Jinja2 repeated the original code. Rejected output never reached the guest.

A further Jinja2 run passed both groups with a deterministic conversion-handler retry after an unchanged model response. This brings the combined development result to 2/4 across runs. Only Jinja2 was rerun after adding the handler. The task had to explicitly request a default for overflow. The traceback identified the conversion and the existing exception handler supplied the fallback. This case informed the retry design and cannot serve as independent validation. A nonzero exit indicates at least one missed repair.

### Follow-up run on the same four cases

The local Qwen2.5-Coder 1.5B workflow passed 4/4 in one run with the original visible and held-out checks. All eight release controls matched expectations. Each proposal passed its first guest validation. The harness now prints the source of each repair.

| Case | Successful candidate |
| --- | --- |
| Click | Local model |
| Jinja2 | Existing conversion-handler rule after an unchanged model reply |
| Werkzeug | Remove an incorrectly exempted character from the URL encoder's safe list |
| Humanize | Clamp the calculated decimal precision to zero at the lower bound |

The last two edits use Python syntax and failure evidence before inference. They require a matching task and a single candidate. The comparison measures the combined workflow on known cases. It does not demonstrate a general increase in model accuracy. No model weights changed.

The hosted Windows job separately exercises a temporary credential through Windows Credential Manager with a simulated transport. The Linux job checks all eight releases without model inference.

## Repeated local inference

Three disposable addition repair, persistence and undo runs per model passed with keep_alive set to zero. Qwen2.5-Coder 1.5B took 7.28, 7.47 and 8.10 seconds, with median 7.47. The 0.5B model took 4.89, 3.22 and 3.23 seconds, with median 3.23. Use `python independence.py --repeat 3` and optionally `--model qwen2.5-coder:0.5b`. The operating system and its disk cache stayed running throughout.


## Local repair checks

We changed one arithmetic operator per module, identified the target function or line and described the intended behavior. Each run allowed two proposals. A success had to pass sandbox checks, restore the exact source and leave the working file unchanged. The new selector limits Python edits to an unambiguous operator. On a failed first attempt a single clear task hint can select a different operator. We count these retries separately from model choices.

| Development set | 0.9 exact | 0.10 exact | Model first | Hint retry |
| --- | ---: | ---: | ---: | ---: |
| Python, Qwen2.5-Coder 1.5B | 2/5 | 5/5 | 3 | 2 |
| JavaScript, Qwen2.5-Coder 0.5B | 4/6 | 6/6 | 3 | 3 |

Run `python python_operator_check.py` and `python arithmetic_check.py qwen2.5-coder:0.5b` with the pinned runtimes and local models. The scripts download public packages. Python used 15 custom assertions on selected modules from five wheels in WASI. We ran the Python cases in two batches on each version.

* The model selected the correct operator in python-dateutil within_delta, boltons subdict and packaging parse_wheel_filename. cachetools hashkey and toolz partition used the retry. On 0.9 only toolz and boltons matched exactly. The dateutil proposal passed checks but differed from the source.
* We replaced an earlier boltons bytes2human trial because the guest lacked zlib. That trial is outside the five scored cases.
* JavaScript first choices succeeded on left-pad, is-sorted and is-power-of-two. lodash.multiply, lodash.divide and repeat-string used retries.

These are injected faults on development fixtures with explicit hints. They measure the combined repair workflow. They do not establish accuracy on unseen bugs or entire packages.

The [initial hosted run](../../actions/runs/50798477961) passed Windows, Linux, Docker and browser checks. A macOS script worker exited with signal 11. Worker crashes remain fatal. See [subsequent checks](../../actions/workflows/sandbox.yml) for reruns with explicit native resource cleanup.

# Forgepad 0.9 preview

## Local arithmetic repairs on six npm modules

Each case changes one operator in a real npm module. We supplied the failing line and a description of the intended behavior. QuickJS in WASI checked the original, the mutation and each candidate against custom assertions (19 across the six modules). A success requires a passing proposal identical to the original source and an unchanged working file. The table shows the successful attempt within a two-proposal limit.

| Module | 0.8 Qwen 1.5B | 0.9 Qwen 1.5B | 0.9 Qwen 0.5B |
| --- | --- | --- | --- |
| lodash.multiply 4.9.0 | Miss | 1 | Miss |
| lodash.divide 4.9.0 | Miss | 1 | 2 |
| left-pad 1.3.0 | Miss | 1 | 1 |
| is-sorted 1.0.5 | Miss | 1 | 1 |
| repeat-string 1.6.1 | Miss | 2 | Miss |
| is-power-of-two 1.0.0 | Miss | 2 | 1 |
| Exact restorations | 0/6 | 6/6 | 4/6 |

The 0.8 baseline used the same harness with free-form line generation. An intermediate letter menu missed the first five cases and the worker exited during the sixth baseline check. A fresh run using direct operator selection completed all six. These are development examples with injected faults, selected lines and custom tests. They measure this repair workflow. They do not measure unaided fault localization, complete upstream suites or general model accuracy. We used installed Qwen2.5-Coder models without training.

After runtime setup, run the following in a trusted source checkout. The harness downloads pinned index.js files from npm, verifies SHA-256, then restricts Python socket connections to local Ollama. A missed repair returns a nonzero exit code.

~~~powershell
python arithmetic_check.py
python arithmetic_check.py qwen2.5-coder:0.5b
~~~

## Local timing and recovery

On Windows x64, three runs of the addition fixture took 7.49, 6.26 and 4.74 seconds for 1.5B (median 6.26), and 4.27, 3.61 and 3.74 seconds for 0.5B (median 3.74). Run python independence.py --repeat 3 with an optional --model name. Each trial requests Ollama keep_alive=0 and checks syntax, persistence and undo. OS caching and other activity can affect these numbers. Physical offline boot remains unverified.

A disposable project saved and exported with 0.8 reopened in place and restored to a new location with 0.9. Both retained memory, history, the edited file and a working undo.

# Forgepad 0.8 preview

## Local Python questions

On a Windows x64 development set of 15 short identifier questions across six packages, the first search result improved from 4/15 correct files in 0.7 to 15/15 in 0.8. The new locate command returned the expected name and file in 15/15 cases without inference.

Qwen2.5-Coder 1.5B returned the exact identifier in 3/15 plain SDK questions and 12/15 with ask_project. The latter supplies a matching definition, its name and location. Two earlier prompts scored 5/15 and 3/15. These cases guided development. The score measures the whole lookup and answer process on familiar examples. It does not establish independent accuracy, code repair success or a change in the weights. The three misses were UndefinedName, html5_parse_legacy_color and just_fix_windows_console.

Run `python project_check.py --questions qwen2.5-coder:1.5b` to compare plain and source-assisted answers. Matching ignores surrounding whitespace and backticks. The file score in this command uses the current index in both modes. To reproduce the old file ranking, use the 0.7 index with the same prepared inputs.

## Sandbox checks

The six selected Python suites below passed 847 active tests with 32 skips. Run `python project_check.py --repair` after runtime setup. The repair checks inject comparison errors into disposable copies and require the original failure, passing tests, byte-exact proposed source and unchanged files on disk.

The cssselect tokenizer repair missed with two attempts, including a rerun using a shorter prompt. With three attempts the model-selected comparison menu restored the original on the last choice. The CLI and SDK now exclude all tried comparisons during a single run. This is a bounded search over three candidates. It does not demonstrate first-choice model accuracy.

An intermediate version shortened all Python comparison prompts. A candidate on roman then triggered a WASI trap or execution budget stop. Forgepad stopped without writing. The final version keeps full context for small functions and shortens menus only for functions over 1,000 characters. On the final rerun, roman passed on the first selection and cssselect on the third. Exact symbol searches ranked the expected file first in 19 of 19 cases.

## Previous script comparison from 0.7

## Local repair comparison on Windows x64

With Qwen2.5-Coder 1.5B and at most two attempts, the previous engine restored 0 of 3 new JavaScript examples. The new engine restored 3 of 3 with identical tasks, selected lines, injected errors and checks. The model picks a label from generated comparison edits. This measures a change in the repair system. The weights stayed the same. The examples informed development, including reducing the menu for multiple comparisons after clamp initially failed. This is a small development benchmark, with no estimate of general accuracy.

Run `python script_check.py --comparisons` after setting up the WASI runtimes and local model. The three packages are [clamp 1.0.1](https://www.npmjs.com/package/clamp/v/1.0.1), [is-natural-number 4.0.1](https://www.npmjs.com/package/is-natural-number/v/4.0.1) and [is-positive 3.1.0](https://www.npmjs.com/package/is-positive/v/3.1.0). The clamp harness adapts the five upstream tape assertions and adds three. The other two harnesses are custom.

Across all eight script modules, 66 checks passed on the originals. Each injected defect failed, and all eight repairs matched the original bytes, saved and rolled back in disposable copies. Three used model selection, one used generated Lua and four used the rule retries listed below. Run `python script_check.py` to repeat the full experiment.

## Upstream Python tests

Run `python project_check.py` to download six pinned source distributions from PyPI into memory. The script verifies SHA-256 before reading Python files and runs unittest inside WASI. No package installation or host import of upstream code is needed. The script also tests exact-name retrieval against these packages.

| Project | Active tests passed | Selection |
| --- | ---: | --- |
| [Pyflakes 3.4.0](https://pypi.org/project/pyflakes/3.4.0/) | 692 | Ten modules imported via unittest adapters, excluding test_api. 18 skipped. |
| [cssselect 1.2.0](https://pypi.org/project/cssselect/1.2.0/) | 12 | Removed the native lxml import and excluded four dependent tests. Renamed the parser iterator attribute next_token to next_item to avoid a filter false positive. |
| [webcolors 1.11.1](https://pypi.org/project/webcolors/1.11.1/) | 36 | Default discovery. One comment abbreviated to avoid a credential filter false positive. |
| [pathspec 0.11.2](https://pypi.org/project/pathspec/0.11.2/) | 61 | Git ignore, wildmatch and MatchFileTest. The initial full run had 36 errors in two classes that create temporary directories. These are excluded from the read-only run. |
| [colorama 0.4.6](https://pypi.org/project/colorama/0.4.6/) | 38 | Five modules imported through a test adapter. Another 14 tests skipped upstream. |
| [roman 4.2](https://pypi.org/project/roman/4.2/) | 8 | Upstream tests.py moved into the discovery directory. |

The prepared inputs are also used for the identifier questions. All fixture edits happen in memory or disposable copies.

## 0.8 release checks

The live Windows x64 suite passed 86 tests before the final short-function prompt adjustment. Both local models passed the addition and rollback check. The calculator repair and rollback passed with the Python process restricted to loopback Ollama. Physical disconnection remains untested.

## Earlier release checks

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
