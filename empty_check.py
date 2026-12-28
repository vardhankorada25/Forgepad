"""Historical function repairs with independent regression assertions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('pydash', 'pydash/arrays.py', 'zip_object',
     ('7.0.0', '65eec35f3be7addcdadf6d1e3c20af77a4db966c2eed08c6eddb19092559e148'),
     ('8.0.5', 'b2625f8981862e19911daa07f80ed47b315ce20d9b5eb57aaf97aaf570c3892f'),
     "def unzip(rows):\n    return list(zip(*rows))\n",
     'Return an empty dictionary for empty pairs. Keep explicit values and nonempty pairs working.',
     """self.assertEqual(f([]), {})""",
     """self.assertEqual(f(iter([])), {})
self.assertEqual(f(iter([('a', 2), ('b', 0)])), {'a': 2, 'b': 0})
self.assertEqual(f(['x'], [False]), {'x': False})
with self.assertRaises(ValueError):
    f([('x',)])"""),
    ('pathvalidate', 'pathvalidate/_common.py', 'findall_to_str',
     ('2.5.2', 'e39a4dfacdba70e3a96d3e4c6ff617a39e991cf242e6e1f2017f1f67c3408d33'),
     ('3.3.1', '5263baab691f8e1af96092fa5137ee17df5bdfbd6cff1fcac4d6ef4bc2e1735f'),
     "",
     'Show each distinct representation once in the comma-separated result.',
     """self.assertEqual(f(['x', 'x']), "'x'")""",
     """self.assertCountEqual(f([1, '1', 1, '1']).split(', '), ['1', "'1'"])
self.assertEqual(f([]), '')
self.assertEqual(f([[0], [0]]), '[0]')"""),
    ('pyparsing', 'pyparsing/diagram/__init__.py', '_visible_exprs',
     ('3.0.9', '5026bae9a10eeaefb61dab2f09052b9f4307d44aee4eda64b309723d8d206bbc'),
     ('3.2.3', 'a749938e02d6fd0b59b356ca504a24982314bb090c383e3cf201c95ef7e2bfcf'),
     """class Element:
    def __init__(self, label='', result=''):
        self.customName = label
        self.resultsName = result
class pyparsing:
    class PositionToken(Element):
        pass
    class ParseElementEnhance(Element):
        pass
    class And:
        class _ErrorStop(Element):
            pass
Marker = pyparsing.PositionToken
Stop = pyparsing.And._ErrorStop
Wrapper = pyparsing.ParseElementEnhance
""",
     'Keep elements with custom names or result names visible. Exclude only non-diagramming types.',
     """self.assertEqual(len(f([Element('a')])), 1)""",
     """a, b = Element(result='out'), Element()
self.assertEqual(f(iter([Marker(), a, Stop(), b, Wrapper('w'), a])), [a, b, a])
self.assertEqual(f([]), [])"""),
]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--retry-larger-local", action="store_true")
    args = parser.parse_args()
    inputs = [(c, extract(c, c[3], args.cache), extract(c, c[4], args.cache)) for c in CASES]
    sys.addaudithook(restrict)
    scores = [run(*row, None if args.controls_only else args.model,
                  retry_larger_local=args.retry_larger_local) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
