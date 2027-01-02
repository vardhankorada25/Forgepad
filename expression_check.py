"""Compare local return completion on historical changes."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [('manim',
  ('0.17.0', '9b9aea1b834b104d7cb173e78e9aacef08917c5da27fd3c4ef85ce881761157b'),
  ('0.19.0', 'aee98d359d85733ea91f459d0ad8168da03593ce2001355432b5e31ca8bcdcaf'),
  'manim/utils/iterables.py',
  'all_elements_are_instances',
  'Stop consuming the iterable at the first non-instance. Keep the result for valid and empty '
  'inputs.',
  '',
  'it=iter([None,1])\nself.assertFalse(fn(it,int))\nself.assertEqual(list(it),[1])',
  "it=iter(['ok',1,'later'])\n"
  'self.assertFalse(fn(it,str))\n'
  "self.assertEqual(list(it),['later'])\n"
  'self.assertTrue(fn([],int))\n'
  'self.assertTrue(fn([1,2],int))'),
 ('wagtail',
  ('5.2', 'a1d78f99d33ade5ac3ce7dca92f570f28513214d4e203421813ba544cd38eac2'),
  ('6.3', '627e4d5c2a47cd8533994503f473da231a782dbd0f1f8f53641e0d994556a0f2'),
  'wagtail/admin/views/home.py',
  'sprite',
  'Serve the sprite as image/svg+xml with charset=utf-8. Keep the current icon data.',
  'def icons(): return payload[0]\n'
  'get_icons=icons\n'
  'def HttpResponse(body,content_type=None): return body,content_type\n'
  "payload=['<svg/>']\n",
  "self.assertEqual(fn(None)[1],'image/svg+xml; charset=utf-8')",
  "for data in ('<svg>abc</svg>', ''):\n"
  '    payload[0]=data\n'
  "    self.assertEqual(fn(object()),(data,'image/svg+xml; charset=utf-8'))"),
 ('polars',
  ('1.35.0', 'd4b2d37c3d3b15723a95639460ed19b7732f08087b038601b4ecd1e1133c0767'),
  ('1.39.0', '4d1198b41bc47561673d9f54d0f595125202a3f53e3502821802958d3e60efe9'),
  'polars/io/spreadsheet/_write_utils.py',
  '_cluster',
  'Raise ValueError during iteration if the last group is incomplete instead of silently dropping '
  'values. Preserve lazy grouping.',
  'from typing import Any, Iterable\n',
  'with self.assertRaises(ValueError):\n    list(fn([1,2,3]))',
  'it=iter(range(6))\n'
  'g=fn(it,3)\n'
  'self.assertIs(iter(g),g)\n'
  'self.assertEqual(list(g),[(0,1,2),(3,4,5)])\n'
  'self.assertEqual(list(fn([])),[])\n'
  'with self.assertRaises(ValueError):\n'
  '    list(fn(range(5),3))')]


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
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    parser.add_argument("--attempts", type=int, choices=[3, 4], default=3)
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
                                  automatic=True, attempts=args.attempts,
                                  expression=not args.baseline)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
