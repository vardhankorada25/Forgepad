"""Opt-in upstream unittest checks. Never import the downloaded code on the host."""
import hashlib
import io
import sys
import tarfile
from pathlib import PurePosixPath
import urllib.request

from forgepad.core import clean, safe_name
from forgepad.wasi import run_snapshot
from offline_test import restrict

PINS = {
    "webcolors": ("1.11.1", "76f360636957d1c976db7466bc71dcb713bb95ac8911944dffc55c01cb516de6"),
    "pathspec": ("0.11.2", "e0d8d0ac2f12da61956eb2306b69f9469b42f4deb0f3cb6ed47b9cce9996ced3"),
    "colorama": ("0.4.6", "08695f5cb7ed6e0531a20572697297273c47b8cae5a63ffc6d6ed5c201be6e44"),
    "roman": ("4.2", "05f335a1b2b0824f827ed42fff84b35909aab9013799145ed4508bdd4fa3b385"),
}


def fetch(name):
    version, digest = PINS[name]
    url = f"https://files.pythonhosted.org/packages/source/{name[0]}/{name}/{name}-{version}.tar.gz"
    with urllib.request.urlopen(url, timeout=25) as response:
        raw = response.read(5_000_000)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Source archive hash mismatch")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for item in archive:
            if not item.isfile() or not item.name.endswith(".py"):
                continue
            path = PurePosixPath(item.name)
            if len(path.parts) < 2 or path.parts[1] not in (name, "tests", "src"):
                continue
            key = "/".join(path.parts[1:])
            if not safe_name(key) or item.size > 100000 or key in files:
                raise ValueError("Unexpected source entry")
            text = archive.extractfile(item).read().decode()
            if key == "src/webcolors.py":
                # This comment resembles an HTTP authorization header.
                text = text.replace("#    in the basic multilingual plane)", "#    in the BMP)")
            if clean(text) != text:
                raise ValueError("Filtered source " + key)
            files[key] = text
    return files


def prepare(name, files):
    if name == "pathspec":
        # Two classes create temporary directories. Keep the guest read-only.
        files.pop("tests/test_pathspec.py")
        files["tests/util_cases.py"] = files.pop("tests/test_util.py")
        files["tests/test_match.py"] = "from tests.util_cases import MatchFileTest\n"
    elif name == "colorama":
        files["tests/test_colorama.py"] = "".join(
            f"from colorama.tests.{module}_test import *\n"
            for module in ("ansi", "ansitowin32", "winterm", "initialise", "isatty"))
    elif name == "roman":
        files["tests/test_roman.py"] = files.pop("src/tests.py")
    return files



def exercise(inputs, debug):
    import tempfile
    from pathlib import Path
    from forgepad import Client
    import shutil
    import uuid
    targets = {
        "pathspec": {"normalize_file": "pathspec/util.py", "lookup_pattern": "pathspec/util.py",
                     "GitWildMatchPattern": "pathspec/patterns/gitwildmatch.py",
                     "GitIgnoreSpec": "pathspec/gitignore.py", "PathSpec": "pathspec/pathspec.py"},
        "webcolors": {key: "src/webcolors.py" for key in (
            "hex_to_name", "name_to_rgb", "normalize_hex", "html5_parse_legacy_color")},
        "colorama": {"AnsiToWin32": "colorama/ansitowin32.py", "StreamWrapper": "colorama/ansitowin32.py",
                     "WinTerm": "colorama/winterm.py", "AnsiCodes": "colorama/ansi.py"},
        "roman": {"fromRoman": "src/roman.py", "toRoman": "src/roman.py"},
    }
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    base.mkdir()
    hits = total = 0
    try:
        for name, files in inputs.items():
            root = base / name
            for path, source in files.items():
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(source.encode())
            with Client(root, state=base/"state") as client:
                for query, expected in targets[name].items():
                    results = client.search(query)
                    total += 1
                    if results and results[0][0] == expected:
                        hits += 1
                    else:
                        print("Miss", query, results[:1])
                if debug and name == "roman":
                    target = "src/roman.py"
                    source = files[target]
                    broken = source.replace("while n >= integer:", "while n > integer:")
                    if broken == source:
                        raise RuntimeError("Missing mutation target")
                    (root/target).write_bytes(broken.encode())
                    checks = []
                    proposal = client.debug(target,
                        "Fix the loop comparison. A numeral equal to the remaining value must also be emitted.",
                        profile="wasi", symbol="toRoman", attempts=2, on_check=checks.append,
                        approve_wasi=lambda folder, n: folder == root.resolve() and n <= 3)
                    if (not proposal or proposal.after != source or not checks[0] or checks[-1]
                            or (root/target).read_bytes() != broken.encode()):
                        raise RuntimeError("Expected exact restoration without saving")
                    print("roman repair", client.repair_method, len(checks)-1, client.usage)
        print(f"Exact symbol top-1 retrieval {hits}/{total}")
    finally:
        shutil.rmtree(base)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--repair", action="store_true", help="Try a local repair on a disposable copy of roman")
    args = parser.parse_args()
    inputs = {name: prepare(name, fetch(name)) for name in PINS}
    sys.addaudithook(restrict)
    failures = []
    for name, files in inputs.items():
        counts = []
        error = run_snapshot(files, 90, report=lambda n, skipped: counts.append((n, skipped)))
        print(name, counts, error or "passed", flush=True)
        expected = {"pathspec": 61, "webcolors": 36, "roman": 8, "colorama": 38}
        if error or not counts or counts[0][0] - counts[0][1] < expected[name]:
            failures.append(name)
    exercise(inputs, args.repair)
    if failures:
        raise SystemExit("Failed: " + ", ".join(failures))


if __name__ == "__main__":
    main()
