"""Historical multi-module regressions. Only WASI imports wheel sources."""
import argparse
import ast
import io
import re
import sys
import zipfile
from pathlib import Path

from forgepad.core import clean, safe_name
from forgepad.wasi import run_snapshot
from multi_check import TEST, evaluate, suite, wheel_bytes
from offline_test import restrict

CLICK = """from click import Command, Context, Option
from click.shell_completion import _is_incomplete_option as incomplete
pair = Option(['--pair', '-p'], nargs=2)
ctx = Command('demo', params=[pair]).make_context('demo', [])
"""
MARKERS = """from packaging.markers import Marker, InvalidMarker
"""
CASES = [
    ("click", ("8.1.0", "19a4baa64da924c5e0cd889aba8e947f280309f1a2ce0947a3e3a7bcb7cc72d6"),
     ("8.3.0", "9b9f285302c6e3064f4330c05f05b81945b2a39544279343e6e7c5f27a9baddc"),
     "True is not false", "click/shell_completion.py", "_is_incomplete_option", None,
     "Use the nearest option in the reverse scan. Older options must not overwrite it.",
     CLICK + """self.assertFalse(incomplete(ctx, ['--pair','--other'], pair))
self.assertTrue(incomplete(ctx, ['--pair','one'], pair))""",
     CLICK + """self.assertFalse(incomplete(ctx, ['-p','--end'], pair))
self.assertTrue(incomplete(ctx, ['--end','-p'], pair))
self.assertFalse(incomplete(ctx, ['--pair','one','two'], pair))
self.assertFalse(incomplete(ctx, [], pair))
self.assertFalse(incomplete(ctx, ['--flag'], Option(['--flag'], is_flag=True)))"""),
    ("packaging", ("23.0", "714ac14496c3e68c99c29b00845f7a2b85f3bb6f1078fd9f72fd20f0570002b2"),
     ("25.0", "29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484"),
     "InvalidMarker not raised", "packaging/_parser.py", "parse_marker", None,
     "Reject trailing input after a complete marker expression. Keep valid expressions working.",
     MARKERS + """self.assertRaises(InvalidMarker, Marker, 'os_name == "posix" junk')
Marker('os_name == "nt"')""",
     MARKERS + """self.assertRaises(InvalidMarker, Marker, 'python_version >= "3.9" )')
self.assertRaises(InvalidMarker, Marker, 'os_name == "nt" os_name == "nt"')
Marker('(os_name == "nt" or os_name == "posix") and python_version > "3"   ')
Marker('"win32" == sys_platform')"""),
]


def sources(name, release, cache):
    data = wheel_bytes(name, *release, cache)
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for path in archive.namelist():
            if not path.startswith(name + "/") or path.count("/") != 1 or not path.endswith(".py"):
                continue
            source = archive.read(path).decode()
            # Fit the per-file limit and avoid false positives in the secret filter.
            if path == "click/core.py":
                tree = ast.parse(source)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.Module)) and ast.get_docstring(node):
                        node.body[0].value.value = ""
                source = ast.unparse(tree) + "\n"
            if path == "click/parser.py":
                source = source.replace("basic combin", "simple combin")
            if name == "packaging":
                source = re.sub(r"\b(\w*?)token\b", r"\1lexeme", source)
            if not safe_name(path) or clean(source) != source or len(source.encode()) > 100000:
                raise ValueError("Unsupported source file " + path)
            files[path] = source
    return files


def check(case, old, new, model):
    for hidden in (False, True):
        test = suite(case, hidden)
        failure = run_snapshot({**old, TEST: test}, 90)
        fixed = run_snapshot({**new, TEST: test}, 90)
        if not failure or case[3] not in failure or fixed:
            raise RuntimeError(f"{case[0]} invalid controls {failure} {fixed}")
    print(case[0], len(old), "modules", sum(len(s.encode()) for s in old.values()),
          "bytes, both controls passed", flush=True)
    return not model or evaluate(case, old, old[case[4]], model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--project", choices=[case[0] for case in CASES])
    args = parser.parse_args()
    inputs = [(c, sources(c[0], c[1], args.cache), sources(c[0], c[2], args.cache))
              for c in CASES if not args.project or args.project == c[0]]
    sys.addaudithook(restrict)
    scores = [check(*row, None if args.controls_only else args.model) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
