"""Six independent package tasks. Freeze the inputs before scoring either model."""
import argparse
from pathlib import Path
import sys

from forgepad.provider import DEFAULT
from historical_check import evaluate, run
from holdout_check import prepare
from offline_test import restrict

CASES = [
    ("textdistance", "textdistance/utils.py", "find_ngrams",
     ("4.6.3", "0cb1b2cc8e3339ddc3e0f8c870e49fb49de6ecc42a718917308b3c971f34aa56"),
     ("range(n)", "range(n + 1)"), "",
     "Return all overlapping windows of exactly n elements.",
     """self.assertEqual(f('abc', 2), [('a','b'),('b','c')])""",
     """self.assertEqual(f([3,4], 1), [(3,), (4,)])
self.assertEqual(f('a', 2), [])
self.assertEqual(f('aaa', 3), [('a','a','a')])"""),
    ("tabulate", "tabulate/__init__.py", "_pipe_segment_with_colons",
     ("0.9.0", "024ca478df22e9340661486f85298cff5f6dcdba14f3813e8830015b9ed1948f"),
     ("w - 2", "w - 1"), "",
     "Keep the centered Markdown separator at the requested width, including both colons.",
     """self.assertEqual(f('center', 5), ':---:')""",
     """self.assertEqual(f('center', 2), '::')
self.assertEqual(f('center', 8), ':------:')
self.assertEqual(f('left', 4), ':---')
self.assertEqual(f('decimal', 4), '---:')"""),
    ("pytimeparse", "pytimeparse/timeparse.py", "_interpret_as_minutes",
     ("1.1.8", "04b7be6cc8bd9f5647a6325444926c3ac34ee6bc7e69da4367ba282f076036bd"),
     ("'.' not in sval", "'.' in sval"), "",
     "Interpret two integer fields as hours and minutes. Leave fractional seconds alone.",
     """self.assertEqual(f('1:02', dict(mins=1, secs=2)), dict(hours=1, mins=2))""",
     """self.assertEqual(f('3:04.5', dict(mins=3, secs=4.5)), dict(mins=3, secs=4.5))
self.assertEqual(f('0:10', dict(mins=0, secs=10)), dict(hours=0, mins=10))
self.assertEqual(f('1:02:03', dict(hours=1, mins=2, secs=3))['secs'], 3)"""),
    ("python-slugify", "slugify/special.py", "add_uppercase_char",
     ("8.0.4", "276540b79961052b66b7d116620b36518847f52d5fd9e3a70164fc8c50faa6b8"),
     ("xlate.capitalize()", "xlate.upper()"), "",
     "Capitalize only the first letter of each new transliteration and lowercase the remainder.",
     """self.assertEqual(f([('x','sh')]), [('X','Sh'), ('x','sh')])""",
     """self.assertEqual(f([('a','tWO')]), [('A','Two'), ('a','tWO')])
self.assertEqual(f([('x','sh'), ('X','Sh')]), [('x','sh'), ('X','Sh')])
self.assertEqual(f([]), [])"""),
    ("urllib3", "urllib3/fields.py", "format_multipart_header_param",
     ("2.2.3", "ca899ca043dcb1bafa3e262d73aa25c465bfb49e0bd9dd5d59f1d0acba2f8fac"),
     ("'%22'", "'%20'"), "",
     "Percent-encode double quotes in multipart parameter values using the correct byte code.",
     """self.assertEqual(f('x','a"b'), 'x="a%22b"')""",
     """self.assertEqual(f('key', b'"a"'), 'key="%22a%22"')
self.assertEqual(f('y', 'a b' + chr(10) + chr(13)), 'y="a b%0A%0D"')"""),
    ("platformdirs", "platformdirs/windows.py", "get_win_folder_if_csidl_name_not_env_var",
     ("3.11.0", "e9d171d00af68be50e9202731309c4e658fd8bc76f55c11c7dd760d023bda68e"),
     ("'Downloads'", "'Documents'"),
     "import posixpath\nfrom types import SimpleNamespace\nos = SimpleNamespace(path=posixpath, environ={})\n",
     "Resolve the downloads folder under the current user profile. Preserve the other folders.",
     """os.environ['USERPROFILE'] = '/test'
self.assertEqual(f('CSIDL_DOWNLOADS'), '/test/Downloads')""",
     """os.environ['USERPROFILE'] = '/other/./user/'
self.assertEqual(f('CSIDL_DOWNLOADS'), '/other/user/Downloads')
self.assertEqual(f('CSIDL_PERSONAL'), '/other/user/Documents')
self.assertIsNone(f('unknown'))"""),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, help="Directory containing name-version.whl files")
    parser.add_argument("--model", action="append", help="Repeat to compare local models")
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    inputs = [prepare(c, args.cache) for c in CASES]
    sys.addaudithook(restrict)
    for row in inputs:
        run(*row, None)
    if args.controls_only:
        return
    passed = True
    for model in args.model or [DEFAULT]:
        print("Scoring", model, flush=True)
        scores = [evaluate(case, broken, model) for case, broken, _ in inputs]
        print(model, sum(scores), "/", len(scores), flush=True)
        passed &= all(scores)
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
