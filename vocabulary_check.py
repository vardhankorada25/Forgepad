"""Check native repair retries on four historical behavior changes."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('bokeh', ('3.1.0', '9d38ed3b130e1e043447694934c02deb1ae4adfeda1136b8b8eaed9cb26de11c'),
     ('3.7.0', '0e53301e5ac26f7545b51961e8851351e809f23a2caa7fc37c44f377ece759c4'),
     "bokeh/util/serialization.py", "convert_date_to_datetime",
     "Convert dates to milliseconds relative to a timezone-aware UTC DT_EPOCH. Interpret the input calendar fields as UTC.",
     """import datetime as dt
DT_EPOCH=dt.datetime(1970,1,1,tzinfo=dt.timezone.utc)
""", "self.assertEqual(fn(dt.date(1970,1,2)),86400000)",
     """self.assertEqual(fn(dt.date(1969,12,31)),-86400000)
self.assertEqual(fn(dt.date(1970,1,1)),0)
self.assertEqual(fn(dt.date(2000,1,1)),946684800000)"""),
    ('matplotlib', ('3.7.1', '2bf092f9210e105f414a043b92af583c98f50050559616930d884387d0772aba'),
     ('3.10.0', '994c07b9d9fe8d25951e3202a68c17900679274dadfc1248738dcfa1bd40d7f3'),
     "matplotlib/rcsetup.py", "validate_sketch",
     "Allow surrounding whitespace and optional parentheses in string sketch settings. Keep None and numeric sequences working and reject invalid lengths.",
     """validate_float=float
def _listify_validator(convert,n):
    def parse(value):
        vals=value.split(',') if isinstance(value,str) else value
        if len(vals)!=n:
            raise ValueError
        return list(map(convert,vals))
    return parse
""", "self.assertEqual(fn('(1,2,3)'),(1,2,3))",
     """self.assertEqual(fn('  (0.5, 4, -3) '),(0.5,4,-3))
self.assertIsNone(fn('  NoNe '))
self.assertIsNone(fn(None))
self.assertEqual(fn([1,2,3]),(1,2,3))
self.assertRaises(ValueError,fn,'(1,2)')"""),
    ('pandas', ('2.0.0', '57c34b79c13249505e850d0377b722961b99140f81dafbe6f19ef10239f6284a'),
     ('2.2.3', '3508d914817e153ad359d7e069d752cdd736a247c322d932eb89e6bc84217f28'),
     "pandas/tseries/frequencies.py", "_is_annual",
     "Migrate annual frequency rules from A to Y, including hyphenated suffixes. Remain case insensitive and stop recognizing the old prefix.",
     "", "self.assertTrue(fn('Y'))",
     """self.assertTrue(fn('y-dec'))
self.assertFalse(fn('a-DEC'))
self.assertFalse(fn('A'))
self.assertFalse(fn('YEAR'))
self.assertTrue(fn('y'))"""),
    ('statsmodels', ('0.13.5', '857d5c0564a68a7ef77dc2252bb43c994c0699919b4e1f06a9852c2fbb588765'),
     ('0.14.4', '81030108d27aecc7995cac05aa280cf8c6025f6a6119894eef648997936c2dd0'),
     "statsmodels/tools/eval_measures.py", "aicc",
     "Return positive infinity when effective degrees of freedom are nonpositive. Preserve the corrected AIC calculation otherwise.",
     """class np:
    inf=float('inf')
""", "self.assertEqual(fn(-2,3,3),float('inf'))",
     """self.assertEqual(fn(0,4,4),float('inf'))
self.assertEqual(fn(-1,3,2),float('inf'))
self.assertAlmostEqual(fn(-5,10,2),10+40/7)
self.assertEqual(fn(3,20,0),-6)"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] in ("bokeh", "matplotlib"):
        case = (*case[:3], "TypeError:" if case[0] == "bokeh" else "ValueError:", *case[4:])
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
    parser.add_argument("--vocabulary", action="store_true")
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        scores = []
        for case, old, _ in rows:
            try:
                passed = evaluate(case, old, old[case[4]], args.model, evidence=True,
                                  automatic=True, attempts=args.attempts, vocabulary=args.vocabulary)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
