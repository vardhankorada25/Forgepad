"""Historical function repairs with independent regression assertions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('attrs', 'attr/validators.py', 'optional',
     ('22.2.0', '29e95c7f6778868dbd49170f98f8818f78f3dc5e0e37c0b1f474e3561b240836'),
     ('25.3.0', '427318ce031701fea540783410126f03899a97ffc6f61596ad581ac2e40e3bc3'),
     """def _AndValidator(items):
    return lambda x: all(check(x) for check in items)
def _OptionalValidator(check):
    return lambda x: x is None or check(x)
""",
     'Handle tuples of validators the same way as lists while preserving single validators.',
     """self.assertTrue(f((bool, str.isalpha))('ok'))""",
     """self.assertTrue(f(bool)(1))
self.assertTrue(f([bool])(None))
self.assertFalse(f([bool])(0))
self.assertFalse(f((bool, str.isalpha))('12'))
self.assertTrue(f(())(3))"""),
    ('babel', 'babel/dates.py', 'get_date_format',
     ('2.12.1', 'b4246fb7677d3b98f501a39d43396d3cafdc8eadb045f4a31be01863f655c610'),
     ('2.17.0', '4d0b53093fdfb4b21c92b5213dba5a1b23885afa8383709427046b21c366e5f2'),
     """LC_TIME = 'de'
class Locale:
    @staticmethod
    def parse(value):
        obj = Locale()
        obj.date_formats = {'medium': value, 'short': (value, 1)}
        return obj
""",
     'Use the default locale when locale is None or empty. Preserve explicit locales.',
     """self.assertEqual(f(locale=None), 'de')""",
     """self.assertEqual(f(), 'de')
self.assertEqual(f('short', 'fr'), ('fr', 1))
self.assertEqual(f('short', ''), ('de', 1))
self.assertEqual(f('short', None), ('de', 1))"""),
    ('black', 'black/cache.py', 'get_cache_dir',
     ('23.1.0', '7a0f701d314cfa0896b9001df70a530eb2472babb76086344e688829efd97d32'),
     ('24.10.0', '3bb2b7a1f7b685f85b11fed1ef10f8a9148bceb49853e47a294a3dd963c1dd7d'),
     """from pathlib import PurePosixPath as Path
__version__ = '23.1'
class os:
    environ = {'BLACK_CACHE_DIR': '/custom'}
def user_cache_dir(app, version=None):
    return '/cache/' + app + ('/' + version if version else '')
""",
     'Use a version subdirectory under both custom and default cache directories. Include __version__ exactly once.',
     """self.assertEqual(str(f()), '/custom/23.1')""",
     """os.environ.clear()
self.assertEqual(str(f()), '/cache/black/23.1')
os.environ['BLACK_CACHE_DIR'] = 'folder/a b'
self.assertEqual(str(f()), 'folder/a b/23.1')
self.assertEqual(str(f()), 'folder/a b/23.1')"""),
    ('babel', 'babel/dates.py', 'get_day_names',
     ('2.12.1', 'b4246fb7677d3b98f501a39d43396d3cafdc8eadb045f4a31be01863f655c610'),
     ('2.17.0', '4d0b53093fdfb4b21c92b5213dba5a1b23885afa8383709427046b21c366e5f2'),
     """LC_TIME = 'it'
class Locale:
    @staticmethod
    def parse(value):
        obj = Locale()
        obj.days = {'format': {'wide': value}, 'stand-alone': {'short': (value, 2)}}
        return obj
""",
     'Use the default for an empty locale or None while looking up day names.',
     """self.assertEqual(f(locale=''), 'it')""",
     """self.assertEqual(f(locale=None), 'it')
self.assertEqual(f('short', 'stand-alone', 'sv'), ('sv', 2))
self.assertEqual(f('short', 'stand-alone', ''), ('it', 2))
self.assertEqual(f(), 'it')"""),
]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--retry-larger-local", action="store_true")
    parser.add_argument("--group", choices=("all", "development", "transfer"), default="all")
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
