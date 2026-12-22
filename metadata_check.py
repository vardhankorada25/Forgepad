"""Historical function, path and generator regressions in three published distributions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ("boltons", "boltons/funcutils.py", "copy_function",
     ('21.0.0', 'b9bb7b58b2b420bbe11a6025fdef6d3e5edc9f76a42fb467afe7ca212ef9948b'), ('25.0.0', 'dc9fb38bf28985715497d1b54d00b62ea866eca3938938ea9043e254a3a6ca62'),
     "from types import FunctionType\n",
     "Preserve keyword-only defaults when copying functions.",
     """def fn(*, color='blue'): return color
self.assertEqual(f(fn).__kwdefaults__, {'color': 'blue'})""",
     """def fn(x=1, *, y=9): return x + y
fn.marker = True
self.assertEqual(f(fn, False)(), 10)
self.assertFalse(hasattr(f(fn, False), 'marker'))
self.assertTrue(f(fn).marker)
self.assertEqual(f(fn)(3, y=4), 7)
self.assertEqual(f(lambda: 42)(), 42)"""),
    ("pathspec", "pathspec/util.py", "normalize_file",
     ('0.11.0', '3a66eb970cbac598f9e5ccb5b2cf58930cd8e3ed86d393d541eaf2d8b1705229'), ('0.12.1', 'a0d503e138a4c123b27490a4f7beda6a01c6f288df0e4a8b79c7eb0dc7b4cc08'),
     "import os, posixpath\nNORMALIZE_PATH_SEPS = ()\n",
     "Normalize path-like objects using the filesystem path protocol. Preserve strings.",
     """class P:
    def __fspath__(self): return './src/a'
self.assertEqual(f(P()), 'src/a')""",
     """class Q:
    def __str__(self): return 'wrong'
    def __fspath__(self): return '/b:c'
self.assertEqual(f(Q(), [':']), 'b/c')
self.assertEqual(f('./d'), 'd')
self.assertEqual(f('/foo/bar'), 'foo/bar')
with self.assertRaises(TypeError): f(12)"""),
    ("more-itertools", "more_itertools/more.py", "split_after",
     ('9.0.0', '250e83d7e81d0c87ca6bd942e6aeab8cc9daa6096d12c5308f3f92fa5e5c1f41'), ('10.7.0', 'd43980384673cb07d2f7d2d918c616b30c659c089ee23953f601d6609c67510e'),
     "",
     "Avoid yielding an empty trailing group when the split limit is reached at the end.",
     """self.assertEqual(list(f([1, 2], lambda x: x == 2, 1)), [[1, 2]])""",
     """even = lambda x: x % 2 == 0
self.assertEqual(list(f(iter([2,4,5]), even, 1)), [[2], [4,5]])
self.assertEqual(list(f(iter([2,4]), even, 2)), [[2], [4]])
self.assertEqual(list(f([2,4], even, 0)), [[2,4]])
self.assertEqual(list(f([], even)), [])
self.assertEqual(list(f([2,3], even)), [[2],[3]])""")
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    inputs = [(c, extract(c, c[3], args.cache), extract(c, c[4], args.cache)) for c in CASES]
    sys.addaudithook(restrict)
    scores = [run(*row, None if args.controls_only else args.model) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
