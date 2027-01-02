# Forgepad Python SDK 0.10.32

## Compact Python repairs

For eligible multiline Python functions, the native local editor sends a short function-only request. It hides the function docstring, parameter and return annotations, and comments from the model. This can reduce copying of obsolete documentation. It also removes potentially useful hints. Reference-based edits, one-line functions and functions with type parameters retain their original context.

Forgepad accepts only a single function with the original or fully annotation-elided interface in this path. It restores original annotations and docstring, checks the syntax tree and applies the usual sandbox and approval rules. Formatting inside a replacement may change and comments may be lost. Review the diff for stale documentation or unintended changes.

## Function completion with retries

Use `Client(root, completion_retry=True)` on the native local route with a selected failing test and up to three attempts. This option cannot be combined with other rebuild modes. It changes how the available requests are spent.

1. For an eligible function, the model receives the compact source and requirement. Forgepad starts the answer with the function header. The response must complete that function without adding another top-level statement.
2. If needed, the normal evidence retry includes the approved failing test.
3. For an eligible final return, the last attempt asks for one expression. Other functions use the usual retry.

An ineligible completion falls back to the standard prompt. The option never raises request or sandbox limits. The reviewer should still check side effects, formatting and comments before approving a save.

## Return expression completion

Set `expression_first=True` on a native local Client with failing-test evidence enabled. Use this mode alone, without another rebuild strategy. On the first attempt for an eligible multiline Python function ending in a value return, Forgepad supplies the function up to the final return and asks for one expression. The model gets the old expression and requirement. This uses one of the existing attempts.

Forgepad checks that only the final return value changes in the syntax tree. Calls inside expressions can still have side effects. Run the sandbox checks and review the patch before applying it. Other attempts follow the regular repair path.

## Demonstration retry

Opt in with `Client(..., demonstration_retry=True)` on the native local route. With a selected failing test and three approved attempts, the third native compact request can include two fixed examples of edits to unrelated toy functions. The examples use separate user and assistant messages. They consume context but add no extra generation or sandbox run. A prompt over the combined character budget omits both examples. Other rebuild modes cannot be combined with demonstrations. This does not train the model or load previous sessions.

## Repeated local Python repairs

When a named Python repair uses native inference, Forgepad compares its executable statements with the original and every previously tested candidate. Formatting, comments, docstring changes and standalone top-level pass statements cannot justify another sandbox run. Equivalent logic written in a different form can still get through.

Opt in using `Client(root, vocabulary_retry=True)`. With approved failing test context and at least three attempts, a structurally unchanged second answer now triggers a different third request. It supplies the task, function signature, referenced names and a bounded list of attributes and literals. It omits the original implementation, rejected answers and test. The SDK restores the original docstring, checks the interface and validates changes in the sandbox. Review for lost comments and unintended changes before saving. This retry uses the existing attempt budget. The optional body-only strategy has separate prompts.

## Local function body edits

Use `Client(root, body_only=True)` with an approved Python WASI `test_context` to request a JSON object containing the corrected statements. This requires native local inference. It cannot be combined with `rebuild_from_test`. Without a matching failing method the standard repair path applies.

The first body request uses the task and original function without the test. The next attempt can include the approved example. A trailing exact AST copy of the approved example or its complete statement list after a function can be discarded in this mode and in standard native test-context retries.

Forgepad owns the signature and docstring. It checks JSON shape, parses statements and rejects malformed or unchanged output before guest execution. A full function inside the body field must match the existing interface. The generation limit is 512 output tokens per attempt. Truncation or invalid output consumes an attempt. Review changes before saving. Formatting inside the function may change and comments can be lost. This mode is optional and the default remains unchanged.

## Experimental feature - rebuilding from a failing test

Opt in with `Client(root, rebuild_from_test=True)` and supply an approved Python WASI `test_context`. If Forgepad can identify one failing test, the second local attempt uses a function skeleton, original documentation, up to 32 referenced names, the task and that test. It omits the faulty implementation and previous answers. The same generation and sandbox limits apply. Without matching evidence the standard path remains active.

The option is disabled by default. Review the diff before saving. Rebuilding can change behavior beyond the failing example and AST formatting can remove comments within the function. The signature and original docstring are checked or restored.


## Local Python retries

With a matching test_context, native retries distinguish unchanged logic from syntax failures. The prompt receives a fixed hint for known rejection types. Other rejections receive generic guidance. The model never receives raw rejection messages. Attempt three uses the original function and requirement alone. On attempt four, native Ollama can select a numbered statement line and insert before it, insert after it or replace that line. The prompt includes the original function, task and bounded diagnostic. Forgepad restores indentation and limits the edit to eight lines and 800 characters. It rejects malformed, repeated and structurally unchanged proposals before sandbox verification. Functions without eligible anchors retain the whole-function path. The default two attempts are unchanged. On later attempts, the prompt can include both the failed diff and the rejection hint.

A single short assertion can be summarized on the initial native Python request. The full failure remains available for validation. With test_context and an approved attempts value of 3 to 5, repeated rejected replies can now use the remaining attempts with different instructions. The default stays at two. Rejections consume a generation attempt and never run as guest code.

On a native local retry with failing test context, Forgepad can recover missing parameter and return annotations from the selected function. It reuses the original header only if the recovered signature matches, then performs the usual merge checks. Changed defaults, parameter names and conflicting annotations still fail validation. Tests and diff review remain necessary.

## From failing tests to a proposed repair

For trusted Python projects with unittest tests under tests/, install the [WASI runtime](WASI.md) and start local Ollama. No target path or function name is required.

```python
from forgepad import Client

with Client(".") as client:
    proposal = client.auto_debug(
        "Preserve fractional prices in the cart total.",
        approve_wasi=lambda root, runs: input(f"Allow up to {runs} WASI runs for {root}? ") == "yes",
        approve_target=lambda f: input(f"Send {f.path!r} {f.symbol!r} to local Ollama? ") == "yes",
    )
    if proposal:
        print(proposal.patch)
        client.apply(proposal, approve=lambda p: input("Save this diff? ") == "yes")
```

The default budget covers detection, baseline validation and up to two candidate validations. A passing suite returns None. The top finding is advisory and may be wrong. Unsupported, absent or ambiguous targets stop the operation. Review the selected file before approving. A successful proposal remains in memory until you explicitly accept it. Use a separate client for each concurrent operation. Only one top-level function can change. The optional test_context parameter below also works here.

## Check an installed wheel

Run `python acceptance.py PATH_TO_TRUSTED_WHEEL` from the source directory with Python 3.11+ and pip supporting --python. It installs the wheel without indexes or dependencies into a temporary virtual environment, then checks recovery in fresh interpreters with simulated generation. Add `--local-model` for live CLI and SDK tests using local Ollama and preloaded weights. The Python network guard does not control other processes. On Windows, `--disconnected` includes live tests and checks network availability before and after. It never changes adapter settings. A cold boot and a separate clean computer require independent observation.

## Give a local repair the failing test

When a traceback shows the symptom but misses the expected behavior, select one small, non-sensitive Python test file. For example, in a project with a cart module and unittest suite, pass your usual approval callback.

```python
proposal = client.debug(
    "cart.py", "Keep fractional prices when calculating the total.",
    profile="wasi", symbol="total", attempts=2,
    test_context="tests/test_cart.py", approve_wasi=confirm_snapshot,
)
if proposal:
    print(proposal.patch)
```

This option requires native Ollama. The path must be a Python file under `tests/`. Only select a file whose contents are safe to share with your local model. A traceback is untrusted and may identify a different method within that file. It cannot choose another path. The first attempt uses the usual prompt. On a retry after rejection or failed validation, Forgepad adds one matching method of up to 1,600 characters and a short diagnostic. It includes a bounded diff if an earlier change failed. If the frame is missing, ambiguous or too large, regular repair logic applies. Test context cannot be combined with return type widening.

The same keyword works with `Client.repair` and a trusted validator that supplies WASI-style tracebacks. Use the WASI debug profile for untrusted code. The repair still requires review before writing.


## Opting into a wider result type

By default a focused Python repair preserves the return annotation. For a local WASI debug session, pass `allow_float_return=True` with `symbol` and a task asking to add true division. This permits one specific edit to a three-argument operator dispatcher taking a string and two integers. Forgepad can copy the guarded floor division branch, use true division in the copy and widen `int | None` to `int | float | None`. Review callers that rely on integer results before accepting the diff. The same option is available to `Client.repair` with a trusted validator. Use `Client.debug` with the WASI profile to execute untrusted Python tests.

## Local generation limits

Use `Client(root, max_local_requests=2)` to limit local generation attempts on a synchronous client. Inspect `client.local_requests_left` for the remaining count. The default is unlimited. Zero disables local generation. Failed attempts count, including failures during model discovery. Once exhausted, the next attempt raises PermissionError before any model connection. Rule-only proposals do not spend attempts. This setting applies to native Ollama and loopback endpoints. External routes retain their separate explicit approval and request limit.

With both Qwen models installed, use `Client(root, model="qwen2.5-coder:0.5b", retry_larger_local=True, max_local_requests=2)` to retry a rejected scoped Python proposal with local Qwen2.5-Coder 1.5B. Use `debug` with `profile="wasi"`, a function symbol and at least two attempts. A rejected response such as unchanged code consumes an attempt. The next attempt uses the larger model with the original task. This does not increase the generation limit or fetch missing weights. It is disabled by default and incompatible with custom endpoints and remote approval. The selected model stays unchanged for later tasks. Continue to review the diff before applying.

Use Python 3.11+ from the extracted source folder. Start your trusted local Ollama with qwen2.5-coder:1.5b installed. Run **python sdk_check.py** for a disposable repair and undo check. The wheel contains the library, CLI and desktop modules. Scripts and guides live in the source ZIP. To install the wheel manually inside an already activated virtual environment, run the following from its containing directory.

~~~powershell
python -m pip install --no-index --no-deps .\forgepad-0.10.5-py3-none-any.whl
~~~

## Detect script failures

```python
from forgepad import Client

with Client("./my-project") as client:
    reports = client.detect_scripts(
        profile="scripts",
        approve_wasi=lambda root, n: input(f"Run {n} isolated suites under {root}? ") == "yes",
    )
    for report in reports:
        print(report.path, report.test, report.checks, report.issue or "passed")
        for hit in report.findings:
            print(hit.case, hit.test_line, hit.symbol, hit.line)
```

Select one language with `profile="js"`, `"ts"`, `"rb"` or `"lua"`. The scan accepts 1 to 16 pairs. The timeout applies separately to each pair. An issue with zero completed checks indicates an incomplete run. Ambiguous pairing, a missing runtime, timeout, cancellation or a changed snapshot aborts the scan. A module with no paired suite is outside the scan. For a selected source, use `client.debug(report.path, task, profile=report.profile, approve_wasi=...)` with a new approval callback. Review the proposal before saving.

## Locate a failure without a file name

```python
from forgepad import Client

def approve(root, runs):
    return input(f"Run {runs} Python WASI suite(s) for {root}? ") == "yes"

with Client("./my-project") as client:
    issue, findings = client.detect(approve_wasi=approve, timeout=60)
    if issue:
        print(issue)
        for hit in findings:
            print(hit.path, hit.line, hit.symbol, hit.failures, hit.passes, hit.traceback)
```

Detection runs a single sandboxed unittest suite. It never calls a model or saves a patch. An empty tuple with a failure means localization was inconclusive. The scan tracks up to 4,096 unique functions per test and returns up to 32 snapshot-validated candidates within a 3,500-character evidence budget. The line is the function definition. For a selected undecorated top-level function, use `client.debug(hit.path, task, profile="wasi", symbol=hit.symbol, approve_wasi=approve)` and review the returned proposal separately.

## Look up a definition or ask a question

~~~python
from forgepad import Client

with Client(".") as client:
    identifier, location = client.locate("choose comparison")
    print(identifier, location)
    answer, source = client.ask_project("How does choose comparison limit prompt length?")
    print(answer, source)
~~~

Both methods rank symbol names by matching words, including snake_case and CamelCase. They inspect up to ten ranked files for Python definitions. A source location uses a project-relative path and one-based starting line. The result is a best guess. Ambiguous requests, ignored files and filtering can select an unrelated definition. No matching eligible definition raises ValueError. Use client.search for alternative files.

For Python methods use a class qualifier, for example `client.locate("Paginator.page")`. A longer dotted path uses its final two identifiers. Exact class and method matches take priority. Multiple definitions of the same class and method can still be ambiguous. General lookup falls back to token ranking when there is no exact match.

For a question like "In Paginator.page, what is the first parameter after self? Reply with just the identifier." ask_project requires a matching class method and sends only the question, method name and ordered parameter names to native Ollama. The model selects a name or unknown. The reply is checked against the choices. For a single direct question phrased as what is the parameter before or after a named anchor, ending with a question mark, the SDK checks the model selection against declaration order and corrects mismatches. A missing anchor or neighbor yields unknown. Other wording may still produce an incorrect model answer. Empty or oversized signatures return unknown locally.

For other questions, only ask_project sends the question and a source excerpt to the installed native Ollama model. The excerpt starts at the definition and includes at most 36 lines and 1,600 characters. The question limit is 2,000 characters. No chat history, external endpoints or automatic edits are used. Files flagged by the credential filter are skipped. The filter can miss sensitive text. Keep private files outside the project or exclude them in .forgepadignore. Review the source because a model can still invent details.

Use client.summary() for local counts and the last eight recorded requests, checks and file events. This reads the project history without sending it to a model. Scoped SDK questions are excluded from the conversation log.

## Preview a fix
Save this as a script beside the forgepad package. Supply a trusted folder containing an existing calc.py. Adjust the task and path to suit your project.

~~~python
from forgepad import Client

def review(change):
    print(change.path, change.patch, sep="\n")
    return input("Save these changes? Type yes ").strip() == "yes"

with Client(r"C:\code\demo") as client:
    print(client.ask("Explain this function", path="calc.py"))
    change = client.propose("calc.py", "Handle an empty list explicitly")
    if client.apply(change, approve=review):
        print("Saved")
        # To review a rollback later, use the same project and state folder.
        # client.apply(client.undo("calc.py"), approve=review)
~~~

## Sandbox debug, review and streaming
Run this from the extracted source folder. The example prints a diff and leaves source untouched. Use the review function above for an approved save.

~~~python
from forgepad import Client
with Client("examples/calculator") as client:
    print(client.search("multiply"))
    change = client.debug("calculator.py", "Fix add to return a + b and multiply to return a * b")
    if change:
        print(change.patch)
        html = client.preview(change)
        # Optional separate model. Its comments are advisory.
        # with Client("examples/calculator", model="qwen2.5-coder:0.5b") as other:
        #     print(client.review(change, reviewer=other))
        # client.apply(change, approve=review)
    print(client.usage)
~~~

Client.debug uses the cases profile by default. See RELEASE-0.3.md for the case format. The experimental docker profile requires approve_container(root, maximum_checks) to return True. Placing test feedback in a remote prompt requires separate remote consent. The optional on_check callback receives a diagnostic or None on success. No generated text is executed on the host.

- client.plan(task) returns a tuple of one to five validated strings. Malformed JSON or a wrong shape raises ValueError. Plans never run as commands.
- client.stream(task, on_text) sends chunks to a trusted callback and returns the final text with native Ollama. Avoid logging sensitive data. Partial chunks can defeat pattern filters.
- client.review(change) requests another inference on the diff. A separate reviewer client can use a different model. No automatic approvals.
- client.preview(change) returns escaped HTML for a read-only report. Treat saved reports as sensitive.
- client.search(query) returns ranked local names and symbols. It updates the local index. This is an explicit repository scan.
- client.usage reports provider input and output token counts when supplied. Counts do not enforce a spend cap.

## Custom static validators in memory
This lower-level API runs your own Python callback in the host process. Use Client.debug for sandboxed automatic debugging.

For a file intended to contain only a double function, compare the syntax tree against the expected implementation. The validator sees the original first. It returns None on success and a short diagnostic on failure. Only supply trusted validator code. Never pass generated source to eval, exec, import or a shell.

~~~python
import ast

def validate(source):
    try:
        expected = ast.parse("def double(x): return x * 2")
        if ast.dump(ast.parse(source)) == ast.dump(expected):
            return None
    except SyntaxError:
        pass
    return "Expected only def double(x): return x * 2"

with Client(r"C:\code\demo") as client:
    change = client.repair("calc.py", "Correct double", validate, attempts=2)
    if change is not None:
        client.apply(change, approve=review)
~~~

An already passing file returns None. A rejected or exhausted repair leaves source alone. Attempts range from 1 to 5. Invalid responses, stale files and validation failures raise exceptions. The caller should surface errors and allow a fresh review. Only the latest proposal from the same open client can be applied once. Inspect before and after for exact line endings. Undo can propose deleting a newly created file. Retain independent backups.

## Privacy and remote access
Only the selected path, file, task, system instructions and any repair feedback or previous suggestion are used in SDK prompts. No automatic project map, notes or chat. Local Ollama uses loopback. Trust the server to stay local. The SDK creates a plaintext SQLite store under FORGEPAD_HOME or ~/.forgepad for snapshots and save events. Pass state= to choose a private directory outside the project. SDK prompts and answers are not added to chat history. Do not send sensitive data. Filters are incomplete.

The exact base https://api.anthropic.com/v1 selects the Anthropic Messages text adapter. Other external bases use the Chat Completions format. For compatible endpoints pass base including /v1 and model explicitly. External requests require HTTPS, FORGEPAD_KEY and a callback for every request. This example demonstrates the consent function for a public test project. Avoid logging the prompt. Keys belong in the process environment. A request limit does not cap cost.

~~~python
def confirm_remote(url, model, messages):
    print(url, model, *messages, sep="\n")
    return input("Send this content and accept potential charges? Type yes ") == "yes"

# with Client(folder, base=endpoint, model=model_id,
#             approve_remote=confirm_remote, max_requests=1) as client:
#     print(client.ask("Explain a Python list"))
~~~

The default external budget is one request per client, maximum ten, with no retries or fallback. A positive remote approval permits transmission only. File writes require separate approval. This interface trusts the calling program and callbacks. It cannot restrict malicious Python, enforce offline behavior on other processes or certify generated code. Use one client on one thread at a time. Use the CLI for approved host commands in trusted repositories only.

## 0.4 WASI
See [WASI.md](WASI.md) for Client.debug with profile="wasi", approve_wasi, optional symbol, runtime setup and the tested trust boundary. Use the runtime directory created by python fetch_runtimes.py when importing the wheel.


See [script profiles](SCRIPTS.md) and [test results](RESULTS.md).

## Arithmetic repair with local Ollama

For Python use profile="wasi", a function name as symbol and "arithmetic operator" in the task. A single-line binary expression with +, -, *, / or % is eligible. The selector preserves the signature and edits one operator token in the body. It rejects ambiguous expressions, nested arithmetic and unsupported operators. The model sees the affected line with a blank. For example, use client.debug("utils.py", "Fix the arithmetic operator. Compute the difference between dates.", profile="wasi", symbol="within_delta", approve_wasi=approve_run).

For Python, JS and TS, if the first selection fails and the task names a single operation, a retry may propose the corresponding untried operator without inference. The SDK identifies that rule as "operator hint retry". Both paths require validation, and saving still requires approval. Check the meaning of the expression in context, especially overloaded operators.

For a simple JavaScript or TypeScript line, use the phrase "arithmetic operator" and a one-line range. Supply a matching forgepad.test.js or forgepad.test.ts and use Client.debug with the corresponding profile. For example, inside a Client session with your own approval callback:

```python
proposal = client.debug("index.js", "Fix the arithmetic operator. Return the product.",
                        profile="js", symbol="L3-3", attempts=2, approve_wasi=approve_run)
```

The model sees the selected expression with one blank and can choose a replacement from +, -, *, / and %. Forgepad excludes the existing operator and failed choices. This path accepts simple spaced expressions up to 220 characters and rejects unsupported lines. It uses a line pattern, so check the surrounding syntax and review the diff. It reports "arithmetic selection" and returns a proposal for separate save approval. External providers and unscoped repairs use ordinary generation.

## Local comparison selection and telemetry

For native Ollama, Client.debug can offer the model a menu of relational operator changes. Use symbol="L3-3" for one simple JS or TS line. For Python use profile="wasi", the function name as symbol, and the word comparison in the task. This is intended for boundary errors. The SDK reports "model selection" in repair_method when it uses a menu. Invalid selections fail before validation. Review the patch even after tests pass.

Client.performance returns the latest available native load, evaluation and total durations in nanoseconds plus token counts. Client.rate_limits copies rate-limit headers from the latest successful response. Client.estimate_usd(input_price, output_price) uses caller-supplied USD prices per million reported tokens across the client session. Missing breakdowns can reduce the estimate. It returns None without reported usage. Provider pricing, caching, other charges and actual account balances are outside this calculation.

Provider rate metadata includes Retry-After and rate-limit headers on HTTP 429 responses when present. The regression test simulates throttling. It does not measure live quota or charges.

## Traceback-guided input checks

For local Python repairs with a selected function, an AttributeError can guide a small edit at function entry. Forgepad matches the named function, parameter and missing attribute to the source. It can offer to convert an instance to text before the existing validation, or raise ValueError for missing and empty inputs. Native Ollama chooses the proposed guard or abstains. The patch still needs validation and review. Check whether a false value such as zero is meaningful for your function before accepting an empty-input check.

## Debug review and retries

For a proposal from Client.debug, apply checks the sandbox inputs after the approval callback returns. A changed input invalidates the proposal. Request a fresh repair. The cases profile checks the source and JSON, script profiles check the source and test script, and Python WASI and Docker check the filtered project snapshot. Files can still change between the comparison and the write. Custom Client.repair validators remain responsible for their own external dependencies.

For a selected Python function, one unchanged or incompatible local reply can trigger a revised prompt within the attempt budget. Rejected replies spend an attempt and receive no sandbox execution. A local numeric conversion retry can extend an existing exception handler when the task names the error and asks for a default or fallback, and the traceback points to a matching conversion. The SDK counts rejected replies' tokens on a subsequent successful retry. Remote routes do not use this retry.
