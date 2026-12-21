"""Verify a guided method repair through the complete Pygments Python package."""
import argparse
import ast
from pathlib import Path
import sys
import tempfile
import uuid
import shutil
import textwrap

from forgepad import Client
from offline_test import restrict
from release_check import PAIRS, TESTS, package, python_case

MODULE = "pygments/formatters/terminal256.py"
NAME = "_build_color_table"
HELD = """from pygments.formatters.terminal256 import Terminal256Formatter
table = Terminal256Formatter().xterm_colors
levels = [0, 95, 135, 175, 215, 255]
self.assertEqual(table[16:232], [(r,g,b) for r in levels for g in levels for b in levels])
self.assertEqual(table[232:], [(v,v,v) for v in range(8,239,10)])"""


def run(old, fixed, explicit=False):
    for body in (TESTS["pygments"], HELD):
        if not python_case(old, body)[0] or python_case(fixed, body)[0]:
            raise RuntimeError("Unexpected release control")
    print("Both pairs of package controls passed", flush=True)
    source = old[MODULE]
    formatter, = [c for c in ast.parse(source).body
                  if isinstance(c, ast.ClassDef) and c.name == "Terminal256Formatter"]
    method, = [n for n in formatter.body
               if isinstance(n, ast.FunctionDef) and n.name == NAME]
    code = ast.unparse(method) + "\n"
    visible = f"""import unittest
from subject import {NAME}
class Palette(unittest.TestCase):
    def test_size(self):
        self.xterm_colors = []
        {NAME}(self)
        self.assertEqual(len(self.xterm_colors), 256)
        self.assertEqual(self.xterm_colors[232], (8, 8, 8))
"""
    tmp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    tmp.mkdir()
    try:
        root = Path(tmp) / "project"
        (root / "tests").mkdir(parents=True)
        target = root / "subject.py"
        target.write_bytes(code.encode())
        (root / "tests/test_palette.py").write_bytes(visible.encode())
        task = ("Fix loop bounds for the 6 x 6 x 6 color cube followed by 24 grayscale "
                "entries starting at brightness 8. Preserve the 16 basic colors.")
        if explicit:
            task += " Use zero-based loop sizes 216 and 24."
        with Client(root, state=Path(tmp) / "state") as client:
            checks = []
            proposal = client.debug("subject.py", task, profile="wasi", symbol=NAME,
                attempts=2, on_check=checks.append,
                approve_wasi=lambda p, n: p == root.resolve() and n == 3)
            print("Method", client.repair_method, "candidate checks", len(checks)-1, flush=True)
            if target.read_bytes() != code.encode():
                raise RuntimeError("Unexpected edit")
            if not proposal or not checks[0] or checks[-1]:
                return False
            candidate, = ast.parse(proposal.after).body
            if not isinstance(candidate, ast.FunctionDef) or candidate.name != NAME:
                return False
            lines = source.splitlines(keepends=True)
            lines[method.lineno-1:method.end_lineno] = [textwrap.indent(proposal.after.rstrip(), "    ") + "\n"]
            patched = {**old, MODULE: "".join(lines)}
            return all(python_case(patched, body)[0] is None for body in (TESTS["pygments"], HELD))
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--explicit", action="store_true", help="Give both loop sizes explicitly")
    args = parser.parse_args()
    inputs = [package("pygments", *pair, args.cache) for pair in PAIRS["pygments"]]
    sys.addaudithook(restrict)
    passed = run(*inputs, explicit=args.explicit)
    print("Package repair passed", passed)
    raise SystemExit(int(not passed))
