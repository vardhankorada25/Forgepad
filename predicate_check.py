"""Historical arithmetic, quoting and predicate regressions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('pydash', 'pydash/numerical.py', 'call_math_operator',
     ('7.0.0', '65eec35f3be7addcdadf6d1e3c20af77a4db966c2eed08c6eddb19092559e148'),
     ('8.0.5', 'b2625f8981862e19911daa07f80ed47b315ce20d9b5eb57aaf97aaf570c3892f'),
     'class pyd:\n    @staticmethod\n    def is_number(v): return isinstance(v, (int, float))\n',
     'Keep zero operands in arithmetic. Apply the default only to missing values.',
     """import operator
self.assertEqual(f(0, 4, operator.mul, 1), 0)""",
     """import operator
self.assertEqual(f(6, 0, operator.mul, 1), 0)
self.assertEqual(f(None, 7, operator.add, 3), 10)
self.assertEqual(f('3', None, operator.mul, 2), 6)
self.assertEqual(f(0, 0, operator.add, 3), 0)"""),
    ('sqlparse', 'sqlparse/utils.py', 'remove_quotes',
     ('0.4.2', '48719e356bb8b42991bdbb1e8b83223757b93789c00910a616a071910ca4a64d'),
     ('0.5.3', 'cf2196ed3418f3ba5de6af7e82c694a9fbdbfecccdfc72e281548517081f16ca'),
     '',
     'Strip matching backticks from SQL identifiers just like existing quotes.',
     """self.assertEqual(f('`col`'), 'col')""",
     """self.assertEqual(f('`a b`'), 'a b')
self.assertEqual(f('"`x`"'), '`x`')
self.assertEqual(f("'s'"), 's')
self.assertEqual(f('`m"'), '`m"')
self.assertEqual(f('bare'), 'bare')
self.assertIsNone(f(None))"""),
    ('mistune', 'mistune/list_parser.py', '_is_loose_list',
     ('3.0.0', '32eaf3c092715730f754903698c99cba8474606f66c72c393ebb7f1dfa5c8c48'),
     ('3.1.3', '1a32314113cff28aa6432e99e522677c8587fd83e3d51c29b82a52409c842bd9'),
     '',
     'Return a boolean for tight lists as well as loose lists. Keep the loose list conditions.',
     """self.assertIs(f([{'type':'paragraph'}]), False)""",
     """self.assertIs(f([]), False)
self.assertIs(f(iter([{'type':'text'}])), False)
self.assertIs(f([{'type':'blank_line'}]), True)
self.assertIs(f([{'type':'paragraph'}]*2), True)"""),
    ('python-slugify', 'slugify/special.py', 'add_uppercase_char',
     ('6.1.2', '7b2c274c308b62f4269a9ba701aa69a797e9bca41aeee5b3a9e79e36b6656927'),
     ('8.0.4', '276540b79961052b66b7d116620b36518847f52d5fd9e3a70164fc8c50faa6b8'),
     '',
     'Process every character mapping and return the same list after iteration, including empty input.',
     """items = [('a', 'aa'), ('b', 'bb')]
self.assertIn(('B', 'Bb'), f(items))""",
     """empty = []
self.assertIs(f(empty), empty)
items = [('X', 'X'), ('c', 'cat'), ('d', 'dog')]
self.assertIs(f(items), items)
self.assertIn(('C', 'Cat'), items)
self.assertIn(('D', 'Dog'), items)
self.assertEqual(len(items), 5)
self.assertEqual(len(f(items)), 5)"""),
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--group", choices=("all", "development", "transfer"), default="all")
    parser.add_argument("--retry-larger-local", action="store_true")
    args = parser.parse_args()
    if args.group == "development":
        CASES = CASES[:3]
    elif args.group == "transfer":
        CASES = CASES[3:]
    inputs = [(c, extract(c, c[3], args.cache), extract(c, c[4], args.cache)) for c in CASES]
    sys.addaudithook(restrict)
    scores = [run(*row, None if args.controls_only else args.model,
                  retry_larger_local=args.retry_larger_local) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
