"""Opt-in Python module repair checks. Download only pinned wheels, never install them."""
import hashlib
import io
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request
import uuid
import zipfile

from forgepad import Client
from forgepad.wasi import wasi_validator
from offline_test import restrict

# Only the named files enter the guest. Each case has one mutation and three assertions.
CASES = [
    ("python-dateutil", "2.9.0.post0", "a8b2bc7bffae282281c8140a97d3aa9c14da0b136dfe83f850eea9a5f7470427",
     "dateutil/utils.py", [], "within_delta", "dt1 - dt2", "dt1 + dt2",
     "Find the difference between two dates.",
     """from datetime import date, timedelta
from dateutil.utils import within_delta as f
a, b = date(2023, 1, 1), date(2023, 1, 3)
self.assertTrue(f(a, b, timedelta(days=2)))
self.assertTrue(f(b, a, timedelta(days=-3)))
self.assertFalse(f(a, b, timedelta(days=1)))"""),
    ("cachetools", "5.5.0", "02134e8439cdc2ffb62023ce1debca2944c3f289d66bb17ead3ab3dede74b292",
     "cachetools/keys.py", [], "hashkey", "args + sum", "args * sum",
     "Concatenate the positional and keyword argument tuples.",
     """from cachetools.keys import hashkey as f
self.assertEqual(f(1, a=2, b=3), f(1, b=3, a=2))
self.assertNotEqual(f(1, a=2), f(2, a=2))
self.assertEqual(f(3), (3,))"""),
    ("toolz", "1.0.0", "292c8f1c4e7516bf9086f8850935c799a874039c8bcf959d47b600e4c44a6236",
     "toolz/itertoolz.py", ["toolz/utils.py"], "partition", "[iter(seq)] * n", "[iter(seq)] + n",
     "Repeat the single iterator reference n times to create groups of size n.",
     """from toolz.itertoolz import partition as f
self.assertEqual(list(f(2, range(3))), [(0, 1)])
self.assertEqual(list(f(2, range(3), pad=None)), [(0, 1), (2, None)])
self.assertEqual(list(f(3, [])), [])"""),
    ("boltons", "24.0.0", "9618695a6ec4f50412e7072e5d78910a00b4111d0b9b549e4a3d60bc321e7807",
     "boltons/dictutils.py", [], "subdict", "set(keep) - set(drop)", "set(keep) + set(drop)",
     "Remove the keys in the drop set from the keep set.",
     """from boltons.dictutils import subdict as f
d = dict(a=1, b=2)
self.assertEqual(f(d, drop=['b']), dict(a=1))
self.assertEqual(f(d, keep=['b']), dict(b=2))
self.assertEqual(f(d, keep=['a'], drop=['a']), {})"""),
    ("packaging", "24.2", "09abb1bccd265c01f4a3aa3f7a7db064b36514d2cba19a2f694fe6150451a759",
     "packaging/utils.py", ["packaging/" + m + ".py" for m in (
         "__init__", "version", "_structures", "_elffile", "tags", "_manylinux", "_musllinux")],
     "parse_wheel_filename", "dashes - 2", "dashes + 2",
     "Leave the final two dashes unsplit to preserve the complete tag.",
     """from packaging.utils import parse_wheel_filename as f
self.assertEqual(f('Demo-1-py3-none-any.whl')[0], 'demo')
self.assertEqual(f('Demo-1-2a-py3-none-any.whl')[2], (2, 'a'))
self.assertEqual(len(f('demo-1-py2.py3-none-any.whl')[3]), 2)"""),
]


def fetch(case):
    import json
    name, version, digest, target, extras = case[:5]
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=25) as response:
        data = json.loads(response.read(2000000))
    url = next(d["url"] for d in data["urls"] if d["digests"]["sha256"] == digest)
    if not url.startswith("https://files.pythonhosted.org/"):
        raise ValueError("Unexpected download host")
    with urllib.request.urlopen(url, timeout=25) as response:
        raw = response.read({"babel": 10500000, "django": 8500000}.get(name, 4000000))
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Wheel hash mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return {path: archive.read(path).decode() for path in [target, *extras]}


def trial(case, files, model):
    import textwrap
    name, _, _, target, _, symbol, good, bad, task, tests = case
    original = files[target]
    from forgepad.focus import Focus
    span = Focus(original, symbol)
    if span.body.count(good) != 1:
        raise ValueError("Ambiguous mutation")
    broken = span.merge(span.body.replace(good, bad))
    test = "import unittest\nclass Regression(unittest.TestCase):\n    def test_case(self):\n"
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    root = base / "project"
    base.mkdir()
    try:
        snapshot = {**files, target: broken, "tests/test_case.py": test + textwrap.indent(tests, "        ")}
        for path, source in snapshot.items():
            (root/path).parent.mkdir(parents=True, exist_ok=True)
            (root/path).write_bytes(source.encode())
        with Client(root, model=model, state=base/"state") as client:
            check = wasi_validator(client._project, target)
            failure = check(original)
            if failure or not check(broken):
                raise RuntimeError(name + " invalid baseline " + str(failure))
            outcomes = []
            try:
                proposal = client.debug(target, "Fix the arithmetic operator. " + task,
                    profile="wasi", symbol=symbol, attempts=2, on_check=outcomes.append,
                    approve_wasi=lambda folder, runs: folder == root.resolve() and runs == 3)
            except (ValueError, SyntaxError) as exc:
                print(name, "rejected", str(exc)[:120], flush=True)
                return False, False
            finally:
                if (root/target).read_bytes() != broken.encode():
                    raise RuntimeError("Unapproved change")
            exact = bool(proposal and proposal.after == original and outcomes[0] and not outcomes[-1])
            print(name, "exact", exact, "attempts", len(outcomes)-1, client.repair_method, flush=True)
            return exact, exact and len(outcomes) == 2
    finally:
        shutil.rmtree(base)


def main(model):
    inputs = [(case, fetch(case)) for case in CASES]
    sys.addaudithook(restrict)
    results = [trial(case, files, model) for case, files in inputs]
    print(model, "exact", sum(x for x, _ in results), "first", sum(y for _, y in results))
    if not all(x for x, _ in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "qwen2.5-coder:1.5b")
