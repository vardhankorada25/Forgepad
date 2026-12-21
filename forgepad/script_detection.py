"""Discover paired script suites. Each module runs in its own WASI guest."""
from dataclasses import dataclass
from pathlib import PurePosixPath
from .scripts import bundle
from .wasi import SCRIPTS, run_snapshot


@dataclass(frozen=True)
class ScriptResult:
    path: str
    test: str
    profile: str
    checks: int
    issue: str | None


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
        results.append(ScriptResult(src, test, ext, counts[0] if counts else 0, issue))
    if plan != pairs(project.files(), profile) or any(project.read(p) != v for p, v in files.items()):
        raise ValueError("Script project changed during detection")
    return tuple(results)
