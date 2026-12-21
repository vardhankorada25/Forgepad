"""Frozen Python repair holdout. Only extracted, pinned functions enter WASI."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from forgepad.provider import DEFAULT
from offline_test import restrict

# Project, module, function, wheel, injected change, imports, task, visible, held-out.
CASES = [
    ("requests", "requests/utils.py", "iter_slices",
     ("2.32.5", "2462f94637a34fd532264295e186976db0f5d453d1cdd31473c85a6a161affb6"),
     ("pos < len(string)", "pos <= len(string)"), "",
     "Do not yield a trailing empty chunk. Keep partial final chunks.",
     """self.assertEqual(list(f('abcd', 2)), ['ab','cd'])
self.assertEqual(list(f('abc', 2)), ['ab','c'])""",
     """self.assertEqual(list(f(b'123', 1)), [b'1', b'2', b'3'])
self.assertEqual(list(f('hello', None)), ['hello'])
self.assertEqual(list(f('abcde', 3)), ['abc','de'])"""),
    ("flask", "flask/helpers.py", "get_load_dotenv",
     ("3.0.3", "34e815dfaa43340d1d15a5c3a02b8476004037eb4840b34910c6e21679d288f3"),
     ("val.lower()", "val"), "from types import SimpleNamespace\nos = SimpleNamespace(environ={})\n",
     "Read the skip flag case insensitively and preserve the caller's default.",
     """os.environ['FLASK_SKIP_DOTENV'] = 'FALSE'
self.assertTrue(f())
os.environ['FLASK_SKIP_DOTENV'] = '1'
self.assertFalse(f())""",
     """os.environ['FLASK_SKIP_DOTENV'] = 'No'
self.assertTrue(f(False))
os.environ.clear()
self.assertFalse(f(False))
self.assertTrue(f())"""),
    ("pygments", "pygments/util.py", "duplicates_removed",
     ("2.19.2", "86540386c03d588bb81d44bc3928634ff26449851e99741617ecb9037ee5ec0b"),
     ("i in seen or i in already_seen", "i in seen and i in already_seen"), "",
     "Remove duplicates and previously excluded items while retaining first occurrence order.",
     """self.assertEqual(f([3,1,3,2], [1]), [3,2])""",
     """self.assertEqual(f(iter('banana')), ['b','a','n'])
self.assertEqual(f([None, 0, None], [0]), [None])
self.assertEqual(f([]), [])"""),
    ("idna", "idna/intranges.py", "_encode_range",
     ("3.10", "946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3"),
     ("start << 32", "start << 16"), "",
     "Pack two unsigned 32-bit bounds into one integer with the start in the upper half.",
     """self.assertEqual(f(1, 7), 4294967303)
self.assertEqual(f(0, 10), 10)""",
     """for a, b in [(2, 70000), (65536, 65537), (11, 4294967295)]:
    self.assertEqual(divmod(f(a, b), 2**32), (a, b))"""),
    ("python-dotenv", "dotenv/parser.py", "make_regex",
     ("1.1.1", "31f23644fe2602f88ff55e1f5c79ba497e01224ee7737937930c448e4d0e24dc"),
     ("re.UNICODE | extra_flags", "re.UNICODE & extra_flags"), "import re\n",
     "Preserve extra regex flags together with Unicode matching.",
     """self.assertIsNotNone(f('cat', re.I).fullmatch('CAT'))""",
     """self.assertIsNotNone(f('^b', re.M).search('a\\nb'))
self.assertIsNone(f('cat').fullmatch('CAT'))
self.assertIsNotNone(f('a.b', re.S | re.I).fullmatch('A\\nB'))""")
]


def prepare(case, cache):
    fixed = extract(case, case[3], cache)
    old, new = case[4]
    if fixed.count(old) != 1 or old == new:
        raise ValueError("Mutation must change exactly one location")
    return case, fixed.replace(old, new), fixed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, help="Directory of project-version.whl files")
    parser.add_argument("--model", default=DEFAULT)
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    inputs = [prepare(c, args.cache) for c in CASES]
    sys.addaudithook(restrict)
    model = None if args.controls_only else args.model
    scores = [run(*row, model) for row in inputs]
    print(model or "controls", sum(scores), "/", len(scores))
    if not all(scores):
        raise SystemExit(1)
