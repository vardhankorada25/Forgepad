"""Historical function repairs with independent regression assertions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('mistune', 'mistune/util.py', 'escape_url',
     ('3.0.0', '32eaf3c092715730f754903698c99cba8474606f66c72c393ebb7f1dfa5c8c48'),
     ('3.1.3', '1a32314113cff28aa6432e99e522677c8587fd83e3d51c29b82a52409c842bd9'),
     "from urllib.parse import quote\nfrom html import escape, unescape\n",
     'Return a URL with literal query separators. Keep percent encoding and decode HTML entities once.',
     """self.assertEqual(f('/search?q=a b&lang=en'), '/search?q=a%20b&lang=en')""",
     r"""self.assertEqual(f('?x=1&amp;y=2'), '?x=1&y=2')
self.assertEqual(f('/\u2603?x=%20&z=<>'), '/%E2%98%83?x=%20&z=%3C%3E')
self.assertEqual(f('?a=&amp;amp;'), '?a=&amp;')
self.assertEqual(f(''), '')"""),
    ('pytest', '_pytest/main.py', 'search_pypath',
     ('7.4.0', '78bf16451a2eb8c7a2ea98e32dc119fd2aa758f1d5d66dbf0a59d69a3969df32'),
     ('8.4.1', '539c70ba6fcead8e78eebbf1115e8b589e7565830d7d006a8723f19ac8a0afb7'),
     """import os
from types import SimpleNamespace
def lookup(name):
    if name == 'bad':
        raise ImportError
    if name == 'missing':
        return None
    paths = {'pkg': '/lib/pkg/__init__.py', 'mod': '/lib/mod.py', 'ns': 'namespace'}
    return SimpleNamespace(origin=paths.get(name), submodule_search_locations=name == 'pkg')
importlib = SimpleNamespace(util=SimpleNamespace(find_spec=lookup))
""",
     'Return None for failed module lookups, including lookup errors and missing origins. Preserve valid paths.',
     """self.assertIsNone(f('missing'))""",
     """self.assertEqual(f('pkg'), '/lib/pkg')
self.assertEqual(f('mod'), '/lib/mod.py')
self.assertIsNone(f('bad'))
self.assertIsNone(f('ns'))
self.assertIsNone(f('other'))"""),
    ('click', 'click/shell_completion.py', 'add_completion_class',
     ('8.1.3', 'bb4d8133cb15a609f44e8213d9b391b0809795062913b383c62be0ee95b1db48'),
     ('8.2.1', '61a3265b914e850b85317d0b3109c7f8cd35a670f963866005d6ef1d5175a12b'),
     "_available_shells = {}\n",
     'Return the registered class so registration works as a decorator. Preserve shell registration.',
     """class Shell:
    name = 'shell'
self.assertIs(f(Shell), Shell)""",
     """class Demo:
    name = 'demo'
self.assertIs(f(Demo, 'alias'), Demo)
self.assertIs(f.__globals__['_available_shells']['alias'], Demo)
self.assertNotIn('demo', f.__globals__['_available_shells'])"""),
    ('babel', 'babel/dates.py', 'get_era_names',
     ('2.12.1', 'b4246fb7677d3b98f501a39d43396d3cafdc8eadb045f4a31be01863f655c610'),
     ('2.17.0', '4d0b53093fdfb4b21c92b5213dba5a1b23885afa8383709427046b21c366e5f2'),
     """LC_TIME = 'it'
class Locale:
    @staticmethod
    def parse(value):
        obj = Locale()
        obj.eras = {'wide':value, 'narrow':(value,2)}
        return obj
""",
     'Use the default for an empty locale or None when looking up era names.',
     """self.assertEqual(f(locale=''), 'it')""",
     """self.assertEqual(f(locale=None),'it')
self.assertEqual(f('narrow','sv'),('sv',2))
self.assertEqual(f('narrow',''),('it',2))"""),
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
