"""Historical Python release comparisons, executed only inside WASI."""
import argparse
import ast
from pathlib import Path
import sys

from large_check import sources
from offline_test import restrict
from package_check import check

WALK = "from nltk.util import acyclic_breadth_first as walk\n"
SIG = "from mypy.constant_fold import constant_fold_binary_int_op as parse\n"
SLICE = "from dask.layers import fractional_slice as cut\n"
TILE = "from keras.src.backend.torch.numpy import tile\n"
HELD = [
    ("dask", ('2022.12.1', 'a833ee774bf702c08d22f31412358d12b007df36c6e8c107f32f17a4b20f1f68'), ('2024.12.1', '1f32acddf1a6994e3af6734756f0a92467c47050bc29f3555bb9b140420e8e19'),
     "AssertionError:", "dask/layers.py", "fractional_slice", None,
     "Return False instead of building an empty slice when the requested side has zero depth.",
     SLICE + """self.assertIs(cut(('x', 1.1), {0:0}), False)
self.assertEqual(cut(('x', 1), {}), ('x', 1))""",
     SLICE + """self.assertIs(cut(('x', 1, 0.9), {1:(2,0)}), False)
self.assertEqual(cut(('x', 1.1), {0:(2,0)})[2], (slice(-2,None),))
self.assertEqual(cut(('x', 0.9), {0:3})[2], (slice(0,3),))"""),
    ("keras", ('3.0.0', 'ff3f3efa2aa5cc134b1d8b85693aab32558b1d9c860630a13f58934e6d1c908d'), ('3.9.0', '71078e833994384f45d5ea192d18f0969a12bd2572a5d15968c755945ad91d1c'),
     "AssertionError:", "keras/src/backend/torch/numpy.py", "tile", None,
     "Convert integer repeats to a one-element tuple before calling the backend. Preserve sequence inputs.",
     TILE + """self.assertEqual(tile('x', 3), ('x', (3,)))
self.assertEqual(tile('y', (2,4)), ('y', (2,4)))""",
     TILE + """self.assertEqual(tile('a', 0), ('a', (0,)))
self.assertEqual(tile('b', 7), ('b', (7,)))
self.assertEqual(tile('c', [1,2]), ('c', [1,2]))"""),
]

CASES = HELD + [
    ("mypy", ('1.0.0', '2efa963bdddb27cb4a0d42545cd137a8d2b883bd181bbc4525b568ef6eca258f'), ('1.15.0', '5469affef548bd1895d86d3bf10ce2b44e33d86923c29e4d675b3e323437ea3e'),
     "AssertionError:", "mypy/constant_fold.py", "constant_fold_binary_int_op", None,
     "Support true division / alongside floor division // with the same zero divisor guard. Preserve all other operators.",
     SIG + """self.assertEqual(parse('/', 5, 2), 2.5)
self.assertIsNone(parse('/', 1, 0))""",
     SIG + """self.assertEqual(parse('/', -7, 2), -3.5)
self.assertIs(type(parse('/', 6, 2)), float)
self.assertEqual(parse.__annotations__['return'], 'int | float | None')
self.assertIsNone(parse('//', 4, 0))
self.assertEqual(parse('//', -3, 2), -2)
self.assertEqual(parse('%', 5, 3), 2)
self.assertIsNone(parse('?', 2, 1))"""),
    ("nltk", ('3.6.7', '22e97be5d6c784d93a52d17860515cc50c5cfcc620b1f5c3747765041255a01e'), ('3.9.1', '4fa26829c5b00715afe3061398a8989dc643b92ce7dd93fb4585a70930d168a1'),
     "AssertionError:", "nltk/util.py", "acyclic_breadth_first", None,
     "Skip already visited nodes before yielding them in breadth-first order. Respect maxdepth.",
     WALK + """edges = {0:[1,2], 1:[3], 2:[3], 3:[]}
self.assertEqual(list(walk(0, edges.get)), [0,1,2,3])""",
     WALK + """edges = {'a':['b','b','c'], 'b':['c','a'], 'c':['d'], 'd':[]}
self.assertEqual(list(walk('a', edges.get, 1)), ['a','b','c'])
self.assertEqual(list(walk('a', edges.get)), ['a','b','c','d'])
self.assertEqual(list(walk('a', edges.get, 0)), ['a'])"""),
]


def snapshot(case, index, cache):
    files = sources(case[0], case[index], cache)
    if case[0] == "nltk":
        files["nltk/__init__.py"] = ""
    if case[0] == "mypy":
        files["mypy/__init__.py"] = ""
        files["mypy/nodes.py"] = "ComplexExpr = Expression = FloatExpr = IntExpr = NameExpr = OpExpr = StrExpr = UnaryExpr = Var = object"
        files["typing_extensions.py"] = "from typing import Final, TypeAlias\n"
    if case in HELD:
        # Run the exact target function without importing native array libraries.
        path = case[4]
        source = files[path]
        node, = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                 and n.name == case[5]]
        assert not node.decorator_list
        parts = path.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            files["/".join(parts[:i]) + "/__init__.py"] = ""
        setup = "import operator\n" if case[0] == "dask" else """from types import SimpleNamespace
torch = SimpleNamespace(tile=lambda x, dims: (x, dims))
def is_tensor(x):
    return False
def convert_to_tensor(x):
    return x
"""
        files[path] = setup + ast.get_source_segment(source, node) + "\n"
    assert case[4] in files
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
