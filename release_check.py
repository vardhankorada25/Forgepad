"""Replay published bugs against immutable public releases inside WASI."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
import urllib.request
import zipfile

from forgepad.detection import validated
from forgepad.wasi import run_snapshot

PAIRS = {
    "pygments": [
        ("2.19.2", "86540386c03d588bb81d44bc3928634ff26449851e99741617ecb9037ee5ec0b"),
        ("2.20.0", "81a9e26dd42fd28a23a2d169d86d7ac03b46e2f8b59ed4698fb4785f946d0176")],
    "markdown": [
        ("3.8", "794a929b79c5af141ef5ab0f2f642d0f7b1872981250230e72682346f7cc90dc"),
        ("3.8.1", "46cc0c0f1e5211ab2e9d453582f0b28a1bfaf058a9f7d5c50386b99b588d8811")],
    "sqlparse": [
        ("0.5.4", "99a9f0314977b76d776a0fcb8554de91b9bb8a18560631d6bc48721d07023dcb"),
        ("0.5.5", "12a08b3bf3eec877c519589833aed092e2444e68240a3577e8e26148acc7b1ba")],
    "attrs": [
        ("25.3.0", "427318ce031701fea540783410126f03899a97ffc6f61596ad581ac2e40e3bc3"),
        ("25.4.0", "adcf7e2a1fb3b36ac48d97835bb6d8ade15b8dcce26aba8bf1d14847b57a3373")],
    "dayjs": [
        ("1.11.20", "9cfdb93f38afcf2d076abecd66d32bfd3383cdf1967654ebc26a26605daf4173"),
        ("1.11.21", "0198dd0b1f760cded169c7e7ff7eaf56bc36c4c22c7c9b7c683e59437ed8700e")]
}

TESTS = {
    "pygments": """from pygments.formatters.terminal256 import Terminal256Formatter
palette = Terminal256Formatter().xterm_colors
self.assertEqual(len(palette), 256)
self.assertEqual(palette[232], (8, 8, 8))
self.assertEqual(palette[-1], (238, 238, 238))""",
    "markdown": """import markdown
self.assertEqual(markdown.markdown("`</>`"), "<p><code>&lt;/&gt;</code></p>")""",
    "sqlparse": """import sqlparse
statements = ['BEGIN TRANSACTION;', 'SELECT 17;', 'SELECT 29;', 'END TRANSACTION;']
self.assertEqual(sqlparse.split(' '.join(statements)), statements)""",
    "attrs": """import attrs
seen = []
@attrs.define
class Widget:
    quantity: int = 4
    def __attrs_pre_init__(self, quantity):
        seen.append(quantity)
Widget(quantity=37)
self.assertEqual(seen, [37])""",
    "dayjs": """check(subject('2020-01-02').format('Y/YYYY'), 'Y/2020');"""
}


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read(2_000_000)


def package(name, version, digest, cache):
    if cache:
        data = (cache / (name + "-" + version + (".js" if name == "dayjs" else ".whl"))).read_bytes()
    elif name == "dayjs":
        raw = fetch(f"https://registry.npmjs.org/dayjs/-/dayjs-{version}.tgz")
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            entry = archive.getmember("package/dayjs.min.js")
            if not entry.isfile() or entry.size > 100000:
                raise ValueError("Unexpected bundle")
            data = archive.extractfile(entry).read()
    else:
        info = json.loads(fetch(f"https://pypi.org/pypi/{name}/{version}/json"))
        url = next(row["url"] for row in info["urls"] if row["digests"]["sha256"] == digest)
        if not url.startswith("https://files.pythonhosted.org/"):
            raise ValueError("Unexpected wheel host")
        data = fetch(url)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Fixture integrity failure")
    if name == "dayjs":
        return {"dayjs.js": data.decode()}
    with zipfile.ZipFile(io.BytesIO(data)) as wheel:
        return {p: wheel.read(p).decode() for p in wheel.namelist() if p.endswith(".py")}


def python_case(files, body):
    import textwrap
    setup, body = body.split("\n", 1)
    tests = ("import unittest\n" + setup + "\nclass Regression(unittest.TestCase):\n"
             "    def test_public_api(self):\n" + textwrap.indent(body, "        ") + "\n")
    evidence = []
    counts = []
    issue = run_snapshot({**files, "tests/test_bug.py": tests}, 100,
                         report=lambda n, skipped: counts.append(n-skipped), trace=evidence.append)
    if counts != [1]:
        raise RuntimeError("Incomplete suite")
    hits = validated(files, evidence[0])
    return issue, hits[:2]


def javascript_case(files, body):
    import shutil
    import tempfile
    import uuid
    from forgepad import Client
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    base.mkdir()
    try:
        root = base / "fixture"
        root.mkdir()
        snapshot = {**files, "dayjs.test.js": body}
        for path, source in snapshot.items():
            (root / path).write_bytes(source.encode())
        with Client(root, state=base / "state") as client:
            result, = client.detect_scripts(approve_wasi=lambda p, n: p == root.resolve() and n == 1)
            if result.checks != 1 or result.path != "dayjs.js":
                raise RuntimeError(result.issue or "Incomplete scan")
            return result.issue, result.path
    finally:
        shutil.rmtree(base)


def run(cache):
    for name, releases in PAIRS.items():
        for index, (version, digest) in enumerate(releases):
            files = package(name, version, digest, cache)
            if name == "dayjs":
                issue, hits = javascript_case(files, TESTS[name])
            else:
                issue, hits = python_case(files, TESTS[name])
            print(name, version, len(files), "files", "failed" if issue else "passed", hits, flush=True)
            if index == 0:
                if not issue or ("case 1: expected" if name == "dayjs" else "AssertionError:") not in issue:
                    raise RuntimeError(issue or "Regression did not reproduce")
            elif issue:
                raise RuntimeError(issue)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    run(parser.parse_args().cache)
