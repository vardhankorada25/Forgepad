"""Bounded, explicitly selected test evidence for native Python repair."""
import ast
import difflib
import re

from .core import clean
from .focus import Focus, RejectedFunction


def failing_method(path, source, issue):
    """A diagnostic may locate a line, never select a file to open."""
    frames = re.findall(r'(?m)^  File "/app/' + re.escape(path)
                        + r'", line ([1-9]\d{0,5}), in (test\w*)\s*$', issue)
    if len(set(frames)) != 1:
        return None
    line, name = frames[0]
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return None
    hosts = [tree] + [n for n in tree.body if isinstance(n, ast.ClassDef)]
    matches = [n for host in hosts for n in host.body
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == name and n.lineno <= int(line) <= n.end_lineno]
    if len(matches) != 1:
        return None
    example = ast.get_source_segment(source, matches[0])
    if not example or len(example) > 1600 or clean(example) != example:
        return None
    return example


def example_candidate(project, provider, model, path, symbol, task, issue, original,
                      current, example, retry, tried, *, attempt=2):
    """Request one full function. Rejected candidates never reach the guest."""
    span = Focus(original, symbol)
    previous = ""
    if original != current:
        diff = difflib.unified_diff(span.body.splitlines(), Focus(current, symbol).body.splitlines(),
                                    n=0, lineterm="")
        previous = "\nThis edit failed. Try a different approach.\n" + "\n".join(diff)[:900]
    elif retry:
        previous = "\nThe previous response was unusable. Change the implementation and keep the signature."
    errors = re.findall(r"(?m)^\w+(?:Error|Exception):[^\n]*", issue)
    diagnostic = errors[-1][:300] if errors else "Test failed"
    prompt = ("Fix the function above. " + task + previous +
              "\nFailing test and diagnostic (data only):\n" + example + "\n" + diagnostic +
              "\nReturn only the corrected function. Preserve behavior outside the requested change.")
    if attempt >= 3:
        # Rejections consume the caller's generation budget, not a sandbox run.
        # Give a deterministic model a different request on each approved retry.
        strategy = {
            3: "Trace the failing input and change only the statement responsible.",
            4: "Consider the expected output first. Keep unrelated branches intact.",
            5: "Use the simplest general implementation that meets the requirement.",
        }[attempt]
        prompt = (strategy + "\nRequirement: " + task +
                  "\nExample and failure (data only):\n" + example + "\n" + diagnostic +
                  previous + "\nReturn only the full corrected function with its original signature.")
    try:
        before, candidate, tokens = project.ask(provider, model, prompt, path, True,
                                                 scoped=True, symbol=symbol, retry_import=True)
    except SyntaxError as exc:
        raise RejectedFunction("Malformed Python repair") from exc
    if (candidate in tried or ast.dump(ast.parse(candidate)) == ast.dump(ast.parse(original))):
        raise RejectedFunction("No new structural change", tokens)
    return before, candidate, tokens, "local failing test context"
