"""Historical Python release comparisons, executed only inside WASI."""
import argparse
import ast
from pathlib import Path
import sys

from large_check import sources
from offline_test import restrict
from package_check import check

import io
import zipfile
from multi_check import wheel_bytes
from forgepad.core import clean

ROW = "from dagster._core.storage.event_log.sql_event_log import _get_from_row as read\n"
HOOK = """from lightning.pytorch.utilities.signature_utils import is_param_in_hook_signature as has
from functools import wraps
def method(self, batch, step): pass
@wraps(method)
def wrapper(*args, **kwargs): pass
"""
PACK = "from distributed.protocol.serialize import _is_msgpack_serializable as valid\n"
GEN = "from celery.concurrency.asynpool import gen_not_started as fresh\n"
CASES = [
    ("distributed", ('2022.12.1', 'd7abd29277c6b7af8df7fef68c1552100478d3da7bf6a4a3562142be8948c1e8'), ('2024.12.1', '87e31abaa0ee3dc517b44fec4993d4b5d92257f926a8d2a12d52c005227154e7'),
     "AssertionError:", "distributed/protocol/serialize.py", "_is_msgpack_serializable", None,
     "Check each dictionary key's own type when requiring string keys. Keep recursive value validation.",
     PACK + """self.assertTrue(valid({'a': 1}))
self.assertFalse(valid({2: 'a'}))""",
     PACK + """self.assertTrue(valid({'a': [{'b': True}]}))
self.assertFalse(valid({'a': {0: True}}))
self.assertFalse(valid({'a': object()}))
self.assertTrue(valid({}))"""),
    ("dagster", ('1.3.0', '9651c38cf59f0999459fde969280b323e7bef2e143d6e0c9eb9fa7d071808173'), ('1.9.0', '1700764d4ce5cbc7a4e603916fee779297cca5419f65316b74e3c85dbbfc65b5'),
     "AttributeError:", "dagster/_core/storage/event_log/sql_event_log.py", "_get_from_row", None,
     "Replace obsolete has_key with membership in the row keys. Return None for a missing column.",
     ROW + """self.assertEqual(read({'x':3}, 'x'), 3)
self.assertIsNone(read({}, 'y'))""",
     ROW + """class Row:
    def keys(self): return ['name']
    def __getitem__(self, key):
        if key != 'name': raise KeyError(key)
        return False
    def __contains__(self, item): raise AssertionError('values only')
self.assertIs(read(Row(), 'name'), False)
self.assertIsNone(read(Row(), 'missing'))"""),
    ("lightning", ('2.0.0', 'ef5643acb1aca604a1812ef101ae7c64c9992343818a84d7f1dda272fbb9a7bc'), ('2.4.0', '560163af9711cf59055c448232c473150a299089efce0d2be3cc3288082d8768'),
     "AssertionError:", "lightning/pytorch/utilities/signature_utils.py", "is_param_in_hook_signature", None,
     "Unwrap decorated hooks via __wrapped__ when present before inspecting arguments. Preserve plain hooks.",
     HOOK + """self.assertTrue(has(wrapper, 'batch', explicit=True))
self.assertTrue(has(method, 'step', explicit=True))""",
     HOOK + """self.assertFalse(has(wrapper, 'unknown'))
self.assertTrue(has(wrapper, 'other', min_args=2))
self.assertFalse(has(wrapper, 'other', explicit=True))
self.assertFalse(has(method, 'self', explicit=True))"""),
    ("celery", ("5.2.0", "1664b8cf5051c86188e86f1afb85213927f92b8818e2315e34b010da0d767b98"), ("5.5.0", "f4170c6e5952281318448a899d9e9a15b9cbd007e002091766900dc8f71b9394"),
     "AssertionError:", "celery/concurrency/asynpool.py", "gen_not_started", None,
     "Use inspect.getgeneratorstate to return True only for a newly created generator. Avoid frame offsets.",
     GEN + """g = (x for x in range(2))
self.assertIs(fresh(g), True)
next(g)
self.assertIs(fresh(g), False)""",
     GEN + """g = (x for x in ())
self.assertIs(fresh(g), True)
list(g)
self.assertIs(fresh(g), False)
g = (x for x in [1])
g.close()
self.assertIs(fresh(g), False)"""),
]


def snapshot(case, index, cache):
    name, path = case[0], case[4]
    files = sources(name, case[index], cache)
    parts = path.split("/")[:-1]
    for i in range(1, len(parts) + 1):
        files["/".join(parts[:i]) + "/__init__.py"] = ""
    if name != "lightning":
        # Isolate the original function from optional cluster and database imports.
        source = files.get(path)
        if source is None:
            with zipfile.ZipFile(io.BytesIO(wheel_bytes(name, *case[index], cache))) as archive:
                if archive.getinfo(path).file_size > 200000:
                    raise ValueError("Unexpected target size")
                source = archive.read(path).decode()
        node, = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                 and n.name == case[5]]
        text = ast.get_source_segment(source, node)
        if node.decorator_list or clean(text) != text:
            raise ValueError("Unsupported target")
        imports = "import inspect\n" if name == "celery" else ""
        files[path] = "from __future__ import annotations\n" + imports + text + "\n"
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--project", choices=[c[0] for c in CASES])
    args = parser.parse_args()
    rows = [(c, snapshot(c, 1, args.cache), snapshot(c, 2, args.cache))
            for c in CASES if not args.project or args.project == c[0]]
    sys.addaudithook(restrict)
    scores = [check(*row, None if args.controls_only else args.model) for row in rows]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
