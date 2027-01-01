"""Compare optional structured body edits with standard repairs on pinned snapshots."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('streamlit', ('1.25.0', '3c561dca1b5430e73b7f2d66bff1d26103936bb4223912ab563ffee881fccc30'),
     ('1.45.0', 'b7d03ec68a23de0f1922ec9a28fbe3fe37d9fb31ad31d6c429d262c3631c2943'),
     "streamlit/type_util.py", "is_namedtuple",
     "Recognize named tuples including subclasses. Require a tuple instance with a callable _asdict method.",
     """from collections import namedtuple
def has_callable_attr(x, name): return callable(getattr(x,name,None))
Point=namedtuple('Point','x y')
class Child(Point): pass
""", "self.assertTrue(fn(Child(1,2)))",
     """class Fake(tuple):
    _fields=('one',)
    _asdict=3
self.assertFalse(fn(Fake()))
self.assertFalse(fn((1,2)))
self.assertTrue(fn(Point(3,4)))
self.assertFalse(fn(type('Other',(),{'_asdict':dict})()))"""),
    ('langchain_core', ('0.2.40', '71fff5cafa4b9c82a3a716e985f071383be452c35d8cc3169b3a393e6857fc99'),
     ('0.3.70', '56f1ce0ab410508e25b3b4b3b87a8ffae38bf16294e5f605ac63a8aff5bc13a4'),
     "langchain_core/indexing/api.py", "_deduplicate_in_order",
     "Deduplicate documents by id instead of hash_. Yield only the first document for each id, preserving order.",
     """from typing import cast
class Doc:
    def __init__(self, identifier, digest):
        self.id=identifier
        self.hash_=digest
a,b,c=Doc('A',1),Doc('A',2),Doc('B',1)
""", "self.assertEqual(list(fn([a,b])),[a])",
     """self.assertEqual(list(fn(iter([c,a,b,c]))),[c,a])
self.assertEqual(list(fn([])),[])
self.assertEqual(list(fn([b,a,c])),[b,c])"""),
    ('great_expectations', ('0.18.1', '8bbaf6ccbe13c50fdc43a0b99c1160375ba557c457c72dc0ca49281f926e37cf'),
     ('1.4.0', '83a3995ff04b554f1c52a9215f4f08dd501db4fa63047e8cfa127718d29ac6bf'),
     "great_expectations/profile/metrics_utils.py", "kwargs_to_tuple",
     "Keep include_config in configuration tuples. Preserve recursive conversion, sort order and other exclusions.",
     "", "self.assertEqual(fn({'include_config':False}), (('include_config',False),))",
     """self.assertEqual(fn({'x':{'include_config':True,'meta':1}}),(('x',(('include_config',True),)),))
self.assertEqual(fn({'include_config':[3,1],'result_format':0,'catch_exceptions':1,'a':2}),
                 (('a',2),('include_config',(1,3))))
self.assertEqual(fn({'meta':42}),())"""),
    ('sqlmesh', ('0.80.0', 'e2482df308e363ac0355b24bbd4b722560e7fea1232ea51aebf1ebe0a06467b0'),
     ('0.160.0', '9d5a432dc4c5c38d9d09ac6cf29703400e039591a1032be5e53378b311f76d44'),
     "sqlmesh/dbt/model.py", "collection_to_str",
     "Render a collection in ascending sorted order, preserving duplicates, single quotes and comma-space separators.",
     "", """self.assertEqual(fn(['z','a']), "'a', 'z'")""",
     """self.assertEqual(fn(iter(['b','b','a'])), "'a', 'b', 'b'")
self.assertEqual(fn([]), '')
self.assertEqual(fn([3,2,1]), "'1', '2', '3'")"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    for files in (old, new):
        # Retain the target and loader. Bound other modules deterministically.
        for name in sorted(set(files) - {case[4], "tests/fixture_loader.py"})[298:]:
            del files[name]
    return case, old, new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    parser.add_argument("--attempts", type=int, choices=[3, 4], default=3)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        enabled = not args.baseline
        print("body_only", enabled, flush=True)
        scores = []
        for case, old, _ in rows:
            try:
                passed = evaluate(case, old, old[case[4]], args.model, evidence=True,
                                  automatic=True, attempts=args.attempts, body_only=enabled)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
