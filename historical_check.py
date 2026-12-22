"""Compare historical upstream functions and local repairs in read-only WASI."""
import argparse
import ast
import hashlib
import io
from pathlib import Path
import shutil
import sys
import tempfile
import textwrap
import uuid
import zipfile

from forgepad import Client
from forgepad.provider import DEFAULT
from forgepad.wasi import run_snapshot
from offline_test import restrict
from python_operator_check import fetch

# PyPI wheel pairs, fixture dependencies, description, visible and held-out tests.
CASES = [
("click", "click/shell_completion.py", "_is_incomplete_argument",
 ("8.1.0", "19a4baa64da924c5e0cd889aba8e947f280309f1a2ce0947a3e3a7bcb7cc72d6"),
 ("8.1.8", "63c132bbbed01578a06712a2d1f497bb62d9c1c0d329b7903a866228027263b2"),
 """class Argument:
    name = 'file'
    nargs = 2
class ParameterSource:
    COMMANDLINE = 1
class Context:
    params = {}
    def get_parameter_source(self, name):
        return 1 if name in self.params else None
""",
 "Completion must handle missing argument values without raising KeyError. Preserve the source and arity checks.",
 """self.assertTrue(f(Context(), Argument()))
c = Context()
c.params = {'file': ('a','b')}
self.assertFalse(f(c, Argument()))""",
 """self.assertFalse(f(Context(), object()))
c = Context()
c.params = {'file': ['a']}
self.assertTrue(f(c, Argument()))
a = Argument()
a.nargs = -1
self.assertTrue(f(Context(), a))
c.params = {'file': ('a','b','c')}
self.assertTrue(f(c, a))"""),
("jinja2", "jinja2/filters.py", "do_int",
 ("3.1.0", "da424924c069a4013730d8dd010cbecac7e7bb752be388db3741688bffb48dc6"),
 ("3.1.6", "85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67"),
 "", "Return the caller's default when a numeric string overflows in the float fallback.",
 """self.assertEqual(f('1e999', 23), 23)
self.assertEqual(f('3.4'), 3)""",
 """self.assertEqual(f('-inf', -13), -13)
self.assertEqual(f('FF', 2, 16), 255)
self.assertEqual(f(None, 9), 9)
self.assertEqual(f('bad'), 0)"""),
("werkzeug", "werkzeug/urls.py", "_urlencode",
 ("2.3.0", "340335057f72974d9281dbaf52c8090a9f9a59ba304ae814bf0656e6559c0020"),
 ("2.3.8", "bba1f19f8ec89d4d607a3bd62f1904bd2e609472d93cd85e9d4e178f472c3748"),
 "from urllib.parse import urlencode\ndef iter_multi_items(query): return query\n",
 "Encode literal plus signs in query data while preserving spaces and other safe characters.",
 """self.assertEqual(f([('q','a+b c')]), 'q=a%2Bb+c')
self.assertEqual(f([('x',None)]), '')""",
 """self.assertEqual(f([('+','/'),('a','@?')]), '%2B=/&a=@?')
self.assertEqual(f([('x','+'),('x','%')]), 'x=%2B&x=%25')"""),
("humanize", "humanize/number.py", "metric",
 ("4.9.0", "ce284a76d5b1377fd8836733b983bfb0b76f1aa1c090de2566fcf008d7f6ab16"),
 ("4.12.3", "2cbf6370af06568fa6d2da77c86edb7886f3160ecd19ee1ffef07979efc597f6"),
 "import math\n", "Prevent negative decimal places at low precision. Preserve SI units and rounding.",
 """self.assertEqual(f(123, 'm', 1), '123 m')
self.assertEqual(f(1200, 'g'), '1.20 kg')""",
 """self.assertEqual(f(-123400, 'W', 2), '-123 kW')
self.assertEqual(f(0), '0.00')
self.assertEqual(f(0.002, 's'), '2.00 ms')""")
]


def extract(case, release, cache):
    name, path, symbol = case[:3]
    version, digest = release
    if cache:
        data = (cache / f"{name}-{version}.whl").read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Wheel hash mismatch")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            source = archive.read(path).decode()
    else:
        source = fetch((name, version, digest, path, []))[path]
    node, = [f for f in ast.parse(source).body
             if isinstance(f, ast.FunctionDef) and f.name == symbol]
    if node.decorator_list:
        raise ValueError("Decorated function")
    if ast.get_docstring(node):
        node.body.pop(0)
    return "from __future__ import annotations\n" + case[5] + ast.unparse(node) + "\n"


def suite(symbol, body):
    return (f"import unittest\nfrom subject import {symbol} as f\n"
            "from subject import *\nclass Regression(unittest.TestCase):\n"
            "    def test_case(self):\n" + textwrap.indent(body, "        ") + "\n")


def run(case, old, fixed, model, *, retry_larger_local=False):
    name, _, symbol, _, _, _, task, visible, held = case
    tests = "tests/test_issue.py"
    target = "subject.py"
    public = suite(symbol, visible)
    private = suite(symbol, held)
    def check(code, test):
        return run_snapshot({target: code, tests: test}, 60)
    for test in (public, private):
        failure = check(fixed, test)
        if failure or not check(old, test):
            raise RuntimeError(f"{name} invalid release controls {failure}")
    print(name, "both release controls passed", flush=True)
    if not model:
        return True
    return evaluate(case, old, model, retry_larger_local=retry_larger_local)


def evaluate(case, old, model, *, retry_larger_local=False):
    """Score a repair after the caller validated both controls for this case."""
    name, _, symbol, _, _, _, task, visible, held = case
    target, tests = "subject.py", "tests/test_issue.py"
    public = suite(symbol, visible)
    private = suite(symbol, held)
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    root = base / "fixture"
    (root/"tests").mkdir(parents=True)
    try:
        (root/target).write_bytes(old.encode())
        (root/tests).write_bytes(public.encode())
        outcomes = []
        with Client(root, model=model, state=base/"state", retry_larger_local=retry_larger_local) as client:
            try:
                proposal = client.debug(target, task, profile="wasi", symbol=symbol,
                    attempts=2, on_check=outcomes.append,
                    approve_wasi=lambda folder, runs: folder == root.resolve() and runs == 3)
            except (ValueError, SyntaxError) as exc:
                print(name, "rejected", ascii(str(exc)[:120]), flush=True)
                return False
            finally:
                if (root/target).read_bytes() != old.encode() or (root/tests).read_bytes() != public.encode():
                    raise RuntimeError("Unapproved change")
            passed = bool(proposal and outcomes[0] and not outcomes[-1]
                          and run_snapshot({target: proposal.after, tests: private}, 60) is None)
            print(name, client.repair_method, "held-out pass", passed, "candidates tested", len(outcomes)-1, flush=True)
            return passed
    finally:
        shutil.rmtree(base)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, help="Existing directory of name-version.whl files")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default=DEFAULT)
    args = parser.parse_args()
    inputs = [(c, extract(c, c[3], args.cache), extract(c, c[4], args.cache)) for c in CASES]
    sys.addaudithook(restrict)
    scores = [run(*row, None if args.controls_only else args.model) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    if not all(scores):
        raise SystemExit(1)
