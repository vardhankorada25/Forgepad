"""Discover paired script suites. Each module runs in its own WASI guest."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from .scripts import bundle
from .wasi import SCRIPTS, run_snapshot


@dataclass(frozen=True)
class ScriptFinding:
    case: int
    test_line: int
    symbol: str
    line: int


@dataclass(frozen=True)
class ScriptResult:
    path: str
    test: str
    profile: str
    checks: int
    issue: str | None
    findings: tuple[ScriptFinding, ...] = ()


def definitions(profile, source):
    """Index simple declaration forms once. Duplicate keys remain ambiguous."""
    names = {}
    default = None
    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if profile == "rb":
            match = re.match(r"def\s+(?:self\.)?(\w+[!?]?)(?=[\s(;]|$)", line)
        elif profile == "lua":
            match = re.match(r"(?:local\s+)?function\s+(?:\w+[.:])?(\w+)\s*\(", line)
            returned = re.fullmatch(r"return\s+(\w+);?", line)
            if returned:
                default = returned[1]
        else:
            match = re.match(r"(?:export\s+)?(?:async\s+)?function\s+([\w$]+)\s*\(", line)
            if profile == "ts" and line.endswith(";") and "{" not in line:
                continue
            if not match:
                match = re.match(
                    r"(?:(?:export\s+)?(?:const|let|var)\s+|(?:module\.)?exports\.)"
                    r"([\w$]+)\s*=\s*(?:function\b|(?:\([^)]*\)|[\w$]+)\s*=>)", line)
            exported = re.fullmatch(r"module\.exports\s*=\s*([\w$]+);?", line)
            if exported:
                default = exported[1]
            direct = re.match(r"module\.exports\s*=\s*function\s*([\w$]*)\s*\(", line)
            if direct:
                default = direct[1] or "module.exports"
                names.setdefault(default, []).append(number)
        if match:
            names.setdefault(match[1], []).append(number)
    return names, default


def locate(profile, source, tests, checks, issue):
    """Conservative hints for straight-line suites. Guest output is untrusted."""
    if not checks or not issue:
        return ()
    cases = []
    comment = {"lua": "--", "rb": "#"}.get(profile, "//")
    for number, raw in enumerate(tests.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(comment):
            continue
        if not re.fullmatch(r"check\s*\(.*\)\s*;?", line) or len(re.findall(r"\bcheck\s*\(", line)) != 1:
            return ()
        cases.append((number, line.partition("(")[2].lstrip()))
    if len(cases) != checks:
        return ()
    failures = {int(n) for n in re.findall(r"(?m)^case ([1-9]\d{0,5}): expected ", issue)}
    names, default = definitions(profile, source)
    hits = []
    for case, (test_line, call) in enumerate(cases, 1):
        if case not in failures:
            continue
        if profile == "rb":
            match = re.match(r"(?:(?:\w+|\(-?\d+\))\.)?(\w+[!?]?)\s*\(", call)
        else:
            match = re.match(r"subject(?:[.:]([\w$]+))?\s*\(", call)
        if match:
            name = match[1] or default
            lines = names.get(name, ())
            if len(lines) == 1:
                hits.append(ScriptFinding(case, test_line, name, lines[0]))
    return tuple(hits)


def pairs(names, profile):
    if profile != "scripts" and profile not in SCRIPTS:
        raise ValueError("Choose scripts, js, ts, rb or lua")
    names = set(names)
    groups = {}
    suites = []
    for name in sorted(names):
        file = PurePosixPath(name)
        ext = file.suffix[1:]
        if ext not in SCRIPTS or profile not in ("scripts", ext):
            continue
        if file.stem.endswith(".test"):
            suites.append((file, ext))
        else:
            groups.setdefault((file.parent, ext), []).append(name)

    found = []
    for file, ext in suites:
        if file.stem == "forgepad.test":
            options = groups.get((file.parent, ext), [])
            if len(options) != 1:
                raise ValueError(f"{file} needs one sibling source or named tests")
            source = options[0]
        else:
            source = str(file.with_name(file.stem[:-5] + file.suffix))
            if source not in groups.get((file.parent, ext), []):
                raise ValueError(f"No matching module for {file}")
        if any(source == row[0] for row in found):
            raise ValueError(f"Multiple suites for {source}")
        found.append((source, str(file), ext))
    if not 1 <= len(found) <= 16:
        raise ValueError("Expected 1 to 16 matching script suites")
    return tuple(found)


def scan(project, profile, approve_wasi, timeout=60, cancelled=None):
    plan = pairs(project.files(), profile)
    if not callable(approve_wasi) or approve_wasi(project.root, len(plan)) is not True:
        raise PermissionError("Script detection needs approval")
    files = {path: project.read(path) for src, test, _ in plan for path in (src, test)}
    results = []
    for src, test, ext in plan:
        if cancelled and cancelled.is_set():
            raise InterruptedError("Script scan cancelled")
        counts = []
        issue = run_snapshot(bundle(ext, files[src], files[test]), timeout, cancelled,
                             lambda n, skipped: counts.append(n - skipped), script=ext)
        if not counts and not issue:
            raise RuntimeError("Script suite returned no results")
        total = counts[0] if counts else 0
        findings = locate(ext, files[src], files[test], total, issue)
        results.append(ScriptResult(src, test, ext, total, issue, findings))
    if plan != pairs(project.files(), profile) or any(project.read(p) != v for p, v in files.items()):
        raise ValueError("Script project changed during detection")
    return tuple(results)
