"""Three-attempt complete-module set. Use identical fixtures for installed SDK comparisons."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ("tox", ('4.0.0', 'e6adcebddfec5e456e5d2884f82b9468e38c4ec6439ec97f7f1fb85d5b1bf846'), ('4.24.2', '92e8290e76ad4e15748860a205865696409a2d014eedeb796a34a0f3b5e7336e'),
     "tox/config/loader/ini/factor.py", "filter_for_env",
     "A line matching several factor groups must be emitted only once. Preserve order and repeated input lines.",
     """from itertools import chain
def find_factor_groups(name):
    return [[(part, False) for part in name.split('-')]]
def expand_factors(rows):
    return rows
x=[('x',False)]
y=[('y',False)]
z=[('z',False)]
""", """self.assertEqual(fn([([x,y],'build')],'x-y'),'build')""",
     r"""rows=[(None,'first'),([z,x,y],'run'),([x],'run'),([z],'omit'),(None,'last')]
self.assertEqual(fn(rows,'x-y'),'first\nrun\nrun\nlast')
self.assertEqual(fn(rows,None),'first\nlast')
self.assertEqual(fn([([x,y],'only')],'y'),'only')"""),
    ("twisted", ('22.4.0', 'f9f7a91f94932477a9fc3b169d57f54f96c6e74a23d78d9ce54039a7f48928a2'), ('24.11.0', 'fe403076c71f04d5d2d789a755b687c5637ec3bcd3b2b8252d76f2ba65f54261'),
     "twisted/web/_flatten.py", "escapedComment",
     "Inside comments escape only the greater-than sign of a closing --> sequence as &gt;. Preserve ordinary greater-than signs and internal dash pairs. Retain trailing dash padding.",
     "", """self.assertEqual(fn('a > b--c'), b'a > b--c')""",
     """self.assertEqual(fn(b'-->x-->'),b'--&gt;x--&gt;')
self.assertEqual(fn('café->-'),'café->- '.encode())
self.assertEqual(fn(b''),b'')
self.assertEqual(fn('a--b'),b'a--b')"""),
    ("sqlfluff", ('2.1.0', '681cecbaed1534e6bcb51e618613c090d8f3d764ab0ac56982e83b9e89930174'), ('3.3.0', '83c29db0e7773bb5075543e2049a919632f6ced8a2b475d6a69879da52b03097'),
     "sqlfluff/utils/identifers.py", "identifiers_policy_applicable",
     "Support the table_aliases policy for aliases inside FROM clauses only. Keep all existing policy behavior.",
     """class Segment:
    def __init__(self, name): self.name=name
    def is_type(self, *names): return self.name in names
f=Segment('from_clause')
a=Segment('alias_expression')
other=Segment('expression')
""", """self.assertTrue(fn('table_aliases',(f,a)))""",
     """self.assertTrue(fn('table_aliases',(f,other,a)))
self.assertFalse(fn('table_aliases',(a,)))
self.assertFalse(fn('table_aliases',(f,other)))
self.assertFalse(fn('table_aliases',()))
self.assertTrue(fn('column_aliases',(a,)))
self.assertFalse(fn('column_aliases',(f,a)))
self.assertTrue(fn('aliases',(f,a)))
self.assertFalse(fn('unknown',(f,a)))"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    for files in (old, new):
        # Retain the target and loader. Bound other modules deterministically.
        for name in sorted(set(files) - {case[4], "tests/fixture_loader.py"})[348:]:
            del files[name]
    return case, old, new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        scores = [evaluate(c, old, old[c[4]], args.model, evidence=True, automatic=True, attempts=3)
                  for c, old, _ in rows]
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
