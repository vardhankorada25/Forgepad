"""Repair full modules, running only the focused functions in Python WASI."""
import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import zipfile

from forgepad import Client
from forgepad.focus import Focus
from forgepad.wasi import run_snapshot
from historical_check import suite
from offline_test import restrict
from python_operator_check import fetch


CASES = [
    ("django", "django/core/validators.py", "validate_ipv4_address",
     ("4.2", "ad33ed68db9398f5dfb33282704925bce044bef4261cd4fb59e4e7f9ae505a78"),
     ("4.2.23", "dafbfaf52c2f289bd65f4ab935791cb4fb9a198f2a5ba9faf35d7338a77e9803"),
     """import ipaddress
def _(s): return s
class ValidationError(Exception):
    def __init__(self, message, **kw): super().__init__(message)
""",
     "Accept IPv4Address instances directly. Preserve validation of text input.",
     """self.assertIsNone(f(ipaddress.IPv4Address('127.0.0.1')))
self.assertRaises(ValidationError, f, '256.0.0.0')""",
     """self.assertIsNone(f(ipaddress.IPv4Address(0)))
self.assertIsNone(f('192.0.2.1'))
for s in ['012.1.1.1', '::1', 'x', '']:
    self.assertRaises(ValidationError, f, s)"""),
    ("babel", "babel/core.py", "parse_locale",
     ("2.12.1", "b4246fb7677d3b98f501a39d43396d3cafdc8eadb045f4a31be01863f655c610"),
     ("2.17.0", "4d0b53093fdfb4b21c92b5213dba5a1b23885afa8383709427046b21c366e5f2"),
     "", "Raise ValueError for missing or empty identifier. Preserve parsing of valid strings.",
     """self.assertRaises(ValueError, f, None)
self.assertEqual(f('de_DE'), ('de','DE',None,None))""",
     """self.assertRaises(ValueError, f, False)
self.assertRaises(ValueError, f, '')
self.assertRaises(ValueError, f, '12')
self.assertEqual(f('zh-Hant-TW', '-'), ('zh','TW','Hant',None))
self.assertEqual(f('fr@euro'), ('fr',None,None,None,'euro'))"""),
    ("black", "black/nodes.py", "is_stub_body",
     ("23.1.0", "7a0f701d314cfa0896b9001df70a530eb2472babb76086344e688829efd97d32"),
     ("24.10.0", "3bb2b7a1f7b685f85b11fed1ef10f8a9148bceb49853e47a294a3dd963c1dd7d"),
     """from collections import namedtuple
Leaf = namedtuple('Leaf', 'type value')
class token: DOT = 7
class syms: simple_stmt = 1; atom = 2
class Node:
    def __init__(self, kind, children, prefix=''):
        self.type, self.children, self.prefix = kind, children, prefix
def stub(prefix, count=3):
    child = Node(syms.atom, [Leaf(token.DOT, '.')]*count, prefix)
    return Node(syms.simple_stmt, [child, None])
""",
     "Exclude ellipsis bodies when the child prefix contains a comment. Allow whitespace alone.",
     """self.assertFalse(f(stub('# note\\n')))
self.assertTrue(f(stub(' ')))""",
     """self.assertFalse(f(stub('  # keep\\n    ')))
self.assertTrue(f(stub('\\n\\t')))
self.assertTrue(f(stub('')))
self.assertFalse(f(stub('', 2)))
self.assertFalse(f(None))"""),
]


def read(case, release, cache):
    name, path = case[:2]
    version, digest = release
    if cache is None:
        return fetch((name, version, digest, path, []))[path]
    wheel = cache / f"{name}-{version}.whl"
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
        raise ValueError("Wheel hash mismatch")
    with zipfile.ZipFile(wheel) as archive:
        return archive.read(path).decode()


def check(case, old, new, model):
    name, path, symbol, _, _, helpers, task, visible, held = case
    original = Focus(old, symbol)

    def test(source, assertions):
        body = Focus(source, symbol).body
        code = "from __future__ import annotations\n" + helpers + body
        return run_snapshot({"subject.py": code, "tests/test_issue.py": suite(symbol, assertions)}, 60)

    for assertions in (visible, held):
        failure = test(old, assertions)
        fixed = test(new, assertions)
        expected = "AssertionError:" if name == "black" else "AttributeError:"
        if not failure or fixed or expected not in failure:
            raise RuntimeError(f"{name} invalid controls {failure} {fixed}")
    print(name, len(old.encode()), "bytes, both controls passed", flush=True)
    if not model:
        return True

    def validate(source):
        if original.merge(Focus(source, symbol).body) != source:
            raise RuntimeError("Changed code outside the selected function")
        return test(source, visible)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        target = root / path
        target.parent.mkdir(parents=True)
        target.write_bytes(old.encode())
        with Client(root, model=model, state=Path(tmp)/"state") as client:
            try:
                proposal = client.repair(path, task, validate, symbol=symbol, attempts=2)
                passed = bool(proposal and test(proposal.after, held) is None)
                print(name, client.repair_method, "held-out pass", passed, flush=True)
                return passed
            except (ValueError, SyntaxError) as exc:
                print(name, "rejected", ascii(str(exc)[:120]), flush=True)
                return False
            finally:
                if target.read_bytes() != old.encode():
                    raise RuntimeError("Unapproved write")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--project", choices=[case[0] for case in CASES])
    args = parser.parse_args()
    inputs = [(c, read(c, c[3], args.cache), read(c, c[4], args.cache))
              for c in CASES if not args.project or args.project == c[0]]
    sys.addaudithook(restrict)
    scores = [check(*row, None if args.controls_only else args.model) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
