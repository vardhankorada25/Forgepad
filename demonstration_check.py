"""Check demonstration retries on five historical behavior changes."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('rasa', ('3.5.0', 'a8092b4ee19e7806a2c3928284ee1a2ecec48f5dbf556563d2b9178302bcbb71'),
     ('3.6.20', '59acb2dfdb83a4e43e84d8ba0c668623406d3f2c15e5e9d12076fc3495d812b3'),
     'rasa/model.py', 'get_latest_model',
     'Pick the archive most recently modified, even if another archive has a newer creation time. Keep directory and empty-path handling.',
     """DEFAULT_MODELS_PATH='models'
class os:
    class path:
        exists = staticmethod(lambda p: True)
        isfile = staticmethod(lambda p: False)
        join = staticmethod(lambda p,s: p+'/'+s)
        getctime = staticmethod(lambda p: p[0])
        getmtime = staticmethod(lambda p: p[1])
class glob:
    files=['az','ba']
    @classmethod
    def glob(cls,pattern):
        return cls.files
""", "self.assertEqual(fn('models'),'az')",
     """glob.files=['za','bb','qd']
self.assertEqual(fn('other'),'qd')
glob.files=[]
self.assertIsNone(fn('other'))
self.assertIsNone(fn(''))"""),
    ('napari', ('0.4.17', '35a580488b279c1148e6fbcdb5962cc04a8204de65182128f1531f2c1bf23f4f'),
     ('0.5.6', 'dbdaeec7567e3083ac5fbd31e46f4cf714c5e535ee83024492a4dbcb361a2fc6'),
     'napari/layers/_layer_actions.py', '_select_linked_layers',
     'Only add linked layers that belong to the current layer list. Preserve the existing selection.',
     """class Layers(list):
    def __init__(self, values):
        super().__init__(values)
        self.selection={values[0]}
def get_linked_layers(*args):
    return {2,3,4}
""", """layers=Layers([1,2])
fn(layers)
self.assertEqual(layers.selection,{1,2})""",
     """for items, expected in [([7,3,5,4],{7,3,4}),([9],{9}),([3,2],{2,3})]:
    layers=Layers(items)
    fn(layers)
    self.assertEqual(layers.selection,expected)"""),
    ('flytekit', ('1.9.0', 'dfb43a1a8a910004f670a0cfd9b99fa8866489dae49f8db261e7d15469e98341'),
     ('1.15.0', 'ed0c5a75a943ff70d3886bc84ec4460e5603225d30a1743f230464591134fdc2'),
     'flytekit/core/tracker.py', 'istestfunction',
     'Also recognize modules ending in _test as test modules. Keep the test_ prefix convention and only inspect the final dotted component.',
     """import types
class inspect:
    def getmodule(name):
        return types.SimpleNamespace(__name__=name) if name else None
""", "self.assertTrue(fn('pkg.billing_test'))",
     """self.assertTrue(fn('storage_test'))
self.assertTrue(fn('a.b.test_math'))
self.assertFalse(fn('test_pkg.normal'))
self.assertFalse(fn('a_test.b'))
self.assertFalse(fn(None))
self.assertFalse(fn('latest'))"""),
    ('xonsh', ('0.13.4', '8a45f617682cd1cc8b20cc7ca0ad713f76f8ca12d5783ef4425d4cca40a619b3'),
     ('0.19.0', '5dbfd992bafc7a6c7d058d3eb5d659c18654ac587c0cec1c2ce70d9b479d11ec'),
     'xonsh/procs/pipelines.py', 'safe_readlines',
     'Return an empty list for a missing handle (None). Preserve read hints and existing error handling.',
     "", "self.assertEqual(fn(None),[])",
     """import io
self.assertEqual(fn(None,5),[])
self.assertEqual(fn(io.StringIO('a\\nb'),1),['a\\n'])
class Broken:
    def readlines(self,hint):
        raise OSError()
self.assertEqual(fn(Broken()),[])"""),
    ('buildbot', ('3.6.0', '1ed646ff1717a5e9410debfd49db3d93dc8b1de428c8fa5f66753a25a4db37c0'),
     ('4.0.0', '8af3372a64018ffef3229a9b1bbaed396d313eb0a68d9e29dab980e74ffc382c'),
     'buildbot/configurators/janitor.py', 'now',
     'Return the current time as a timezone-aware UTC datetime using the datetime module.',
     "import datetime\n", "self.assertIsNotNone(fn().tzinfo)",
     """before=datetime.datetime.now(datetime.timezone.utc)
actual=fn()
self.assertEqual(actual.utcoffset(),datetime.timedelta(0))
self.assertLessEqual(before,actual)
self.assertLessEqual(actual,datetime.datetime.now(datetime.timezone.utc))"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] == "xonsh":
        case = (*case[:3], "AttributeError:", *case[4:])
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
                                  demonstration=not args.baseline)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
