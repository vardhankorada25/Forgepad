"""Package-level WASI checks. Do not import downloaded packages on the host."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request
import uuid
import zipfile

from forgepad import Client
from forgepad.core import clean, safe_name
from forgepad.provider import DEFAULT
from forgepad.wasi import run_snapshot
from offline_test import restrict

# Project, version, wheel digest, omitted modules, target, symbol, mutation,
# task, visible suite and hidden suite. Only the visible suite enters Client.
CASES = [
    ("toolz", "1.0.0", "292c8f1c4e7516bf9086f8850935c799a874039c8bcf959d47b600e4c44a6236",
     (), "toolz/itertoolz.py", "take_nth",
     ("itertools.islice(seq, 0, None, n)", "itertools.islice(seq, 1, None, n)"),
     "Take every nth element beginning with the first item.",
     """import toolz
self.assertEqual(list(toolz.take_nth(2, range(5))), [0, 2, 4])""",
     """from toolz import curried, take_nth
self.assertEqual(list(curried.take_nth(3)(iter('abcdefgh'))), ['a','d','g'])
self.assertEqual(list(take_nth(1, range(3))), [0,1,2])
self.assertEqual(list(take_nth(4, [])), [])"""),
    ("boltons", "24.0.0", "9618695a6ec4f50412e7072e5d78910a00b4111d0b9b549e4a3d60bc321e7807",
     ("boltons/funcutils.py","boltons/tbutils.py","boltons/urlutils.py"),
     "boltons/iterutils.py", "pairwise",
     ("return windowed(src, 2, fill=end)", "return windowed(src, 3, fill=end)"),
     "Return adjacent pairs and preserve the optional end sentinel.",
     """from boltons.iterutils import pairwise
self.assertEqual(pairwise(range(3)), [(0,1), (1,2)])""",
     """from boltons.iterutils import pairwise
from boltons.dictutils import OrderedMultiDict
self.assertEqual(pairwise(iter('x'), end=None), [('x',None)])
self.assertEqual(pairwise([]), [])
self.assertEqual(list(OrderedMultiDict(pairwise('abcd')).items()), [('a','b'),('b','c'),('c','d')])"""),
    ("pytimeparse", "1.1.8", "04b7be6cc8bd9f5647a6325444926c3ac34ee6bc7e69da4367ba282f076036bd",
     (), "pytimeparse/timeparse.py", "_interpret_as_minutes",
     ("'.' not in sval", "'.' in sval"),
     "Interpret two integer fields as hours and minutes. Leave fractional seconds alone.",
     """from pytimeparse.timeparse import timeparse
self.assertEqual(timeparse('1:02', granularity='minutes'), 3720)""",
     """from pytimeparse.timeparse import timeparse
self.assertEqual(timeparse('3:04.5', granularity='minutes'), 184.5)
self.assertEqual(timeparse('0:10', granularity='minutes'), 600)""")
]


def wheel_bytes(distribution, version, digest, cache):
    if cache:
        raw = (cache / f"{distribution}-{version}.whl").read_bytes()
    else:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{distribution}/{version}/json", timeout=25) as response:
            data = json.loads(response.read(2_000_000))
        url = next(d["url"] for d in data["urls"] if d["digests"]["sha256"] == digest)
        if not url.startswith("https://files.pythonhosted.org/"):
            raise ValueError("Unexpected download host")
        with urllib.request.urlopen(url, timeout=25) as response:
            raw = response.read(12_000_000)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Wheel hash mismatch")
    return raw


def load(case, cache):
    name, version, digest, omit, target, _, (old, new) = case[:7]
    distribution = "pyhumps" if name == "humps" else name
    raw = wheel_bytes(distribution, version, digest, cache)
    files = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for path in archive.namelist():
            if not path.startswith(name + "/") or not path.endswith(".py") or path in omit:
                continue
            text = archive.read(path).decode()
            if not safe_name(path) or clean(text) != text or len(text.encode()) > 100000:
                raise ValueError("Unsupported source file")
            files[path] = text
    if files[target].count(old) != 1 or old == new:
        raise ValueError("Expected a unique mutation")
    return files, files[target].replace(old, new)


def suite(case, hidden):
    import textwrap
    extra = ""
    if hidden and case[0] == "pytimeparse":
        extra = "from pytimeparse.tests.testtimeparse import TestTimeparse\n"
    return ("import unittest\n" + extra + "class Integration(unittest.TestCase):\n"
            "    def test_api(self):\n" + textwrap.indent(case[9 if hidden else 8], "        ") + "\n")


TEST = "tests/test_api.py"


def controls(case, files, broken):
    target = case[4]
    for hidden in (False, True):
        snapshot = {**files, TEST: suite(case, hidden)}
        counts = []
        def record(total, skipped):
            counts.append(total - skipped)
        error = run_snapshot(snapshot, 90, report=record)
        if error:
            raise RuntimeError(error)
        failure = run_snapshot({**snapshot, target: broken}, 90, report=record)
        if not failure or "AssertionError:" not in failure or counts[0] != counts[1]:
            raise RuntimeError(f"Invalid negative control: {failure}")
        print(case[0], len(files), "modules", "hidden" if hidden else "visible", counts[0], flush=True)


def evaluate(case, files, broken, model, *, evidence=False, larger=False, automatic=False, attempts=2, rebuild=False, body_only=False, vocabulary=False, demonstration=False, expression=False, completion=False):
    name, target, symbol, task = case[0], case[4], case[5], case[7]
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    root = base / "fixture"
    root.mkdir(parents=True)
    visible = {**files, target: broken, TEST: suite(case, False)}
    try:
        for name_in_repo, source in visible.items():
            path = root / name_in_repo
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.encode())
        checks = []
        with Client(root, model=model, state=base / "state",
                    **({"vocabulary_retry": True} if vocabulary else {}),
                    **({"demonstration_retry": True} if demonstration else {}),
                    **({"completion_retry": True} if completion else {}),
                    **({"expression_first": True} if expression else {}),
                    **({"body_only": True} if body_only else {}),
                    **({"rebuild_from_test": True} if rebuild else {}),
                    **({"retry_larger_local": True} if larger else {})) as client:
            try:
                if automatic:
                    def review(finding):
                        print(name, "ranked first", finding.path, finding.symbol, flush=True)
                        return (finding.path, finding.symbol) == (target, symbol)
                    proposal = client.auto_debug(task, attempts=attempts, timeout=90, on_check=checks.append,
                        approve_target=review, test_context=TEST if evidence else None,
                        approve_wasi=lambda folder, runs: folder == root.resolve() and runs == attempts + 2)
                else:
                    proposal = client.debug(target, task, profile="wasi", symbol=symbol,
                        attempts=2, timeout=90, on_check=checks.append,
                        allow_float_return=name == "mypy",
                        **({"test_context": TEST} if evidence else {}),
                        approve_wasi=lambda folder, runs: folder == root.resolve() and runs == 3)
            except (ValueError, SyntaxError, PermissionError) as exc:
                print(name, "rejected", ascii(str(exc)[:120]), flush=True)
                return False
            finally:
                actual = {p.relative_to(root).as_posix(): p.read_bytes()
                          for p in root.rglob("*") if p.is_file()}
                if actual != {k: v.encode() for k, v in visible.items()}:
                    raise RuntimeError("Fixture changed")
            if not proposal or not checks[0] or checks[-1]:
                return False
            from forgepad.focus import Focus
            if name == "mypy":
                from forgepad.focus import division_proposal
                expected = division_proposal(Focus(broken, symbol))
            else:
                expected = Focus(broken, symbol).merge(Focus(proposal.after, symbol).body)
            if expected != proposal.after:
                raise RuntimeError("Unexpected edit outside selected function")
            counts = []
            error = run_snapshot({**files, target: proposal.after, TEST: suite(case, True)},
                                 90, report=lambda total, skips: counts.append(total - skips))
            passed = error is None and counts == [50 if name == "pytimeparse" else 1]
            print(name, client.repair_method, "hidden", counts, "pass", passed, flush=True)
            return passed
    finally:
        shutil.rmtree(base)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default=DEFAULT)
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    inputs = [(case, *load(case, args.cache)) for case in CASES]
    sys.addaudithook(restrict)
    for row in inputs:
        controls(*row)
    if not args.controls_only:
        scores = [evaluate(*row, args.model) for row in inputs]
        print(args.model, sum(scores), "/", len(scores))
        if not all(scores):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
