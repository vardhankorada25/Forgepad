"""Variable-budget complete-module set. Use identical fixtures for installed SDK comparisons."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('faker', ('12.0.0', '56397929f87baf1d40b794dbcc4edbb9a393ad1d02d865c67f871f5921b9ae4a'), ('33.0.0', '68e5580cb6b4226710886e595eabc13127149d6e71e9d1db65506a7fbe2c7fce'),
     "faker/utils/loading.py", "get_path",
     "For an unfrozen module with no file location raise RuntimeError. Preserve frozen package resolution.",
     """from pathlib import Path
from types import SimpleNamespace as NS
sys=NS(frozen=False)
m=NS(__file__=None,__package__='pkg.sub')
""", """with self.assertRaises(RuntimeError): fn(m)""",
     """m.__file__='/tmp/demo/a.py'
self.assertEqual(fn(m),'/tmp/demo')
m.__file__=None
m.__package__='lib'
with self.assertRaises(RuntimeError): fn(m)
sys.frozen=True
sys._MEIPASS='/bundle'
self.assertEqual(fn(m),'/bundle/lib')"""),
    ('dateparser', ('1.1.1', '9600874312ff28a41f96ec7ccdc73be1d1c44435719da47fea3339d55ff5a628'), ('1.2.2', '5a5d7211a09013499867547023a2a0c91d5a27d15dd4dbcea676ea9fe66f2482'),
     "dateparser/conf.py", "_check_parsers",
     "Allow negative-timestamp as a parser name. Preserve validation of unknown and duplicate values.",
     """SettingValidationError=ValueError
def _check_repeated_values(name, values):
    if len(set(values))!=len(values): raise ValueError(name)
""", """try: fn('PARSERS',['negative-timestamp'])
except ValueError: self.fail('parser rejected')""",
     """try: fn('PARSERS',['timestamp','negative-timestamp','custom-formats'])
except ValueError: self.fail('valid mix rejected')
with self.assertRaises(ValueError): fn('PARSERS',['other'])
with self.assertRaises(ValueError): fn('PARSERS',['timestamp']*2)"""),
    ('yt-dlp', ('2023.3.4', '40ca421407ce07c8fd700854fd978d58526ec6fff3468caa34ff1c7333b8dc34'), ('2025.3.31', '8ecb3aa218a3bebe431119f513a8972b9b9d992edf67168c00ab92329a03baec'),
     "yt_dlp/jsinterp.py", "_js_div",
     "Correct division involving zero. Zero over a nonzero number gives zero, nonzero over zero gives positive infinity. Undefined operands and zero over zero give NaN.",
     """import math
JS_Undefined=object()
""", """self.assertEqual(fn(0,5),0)""",
     """self.assertEqual(fn(4,0),float('inf'))
self.assertTrue(math.isnan(fn(0,0)))
self.assertTrue(math.isnan(fn(JS_Undefined,2)))
self.assertEqual(fn(8,2),4)
self.assertEqual(fn(0,-2),0)"""),
    ('openstackSDK', ('1.0.0', 'bba32de357f4e9523a2e710678d28893d068b757d0bb0832016efe8a0c7fbfa8'), ('4.5.0', '8ee80c594a2b710a3f4dc6a75334455bb8deb40f0bd42a706520210e82efc171'),
     "openstack/image/v2/_proxy.py", "_get_name_and_filename",
     "Ignore directories when resolving image files, including when trying an appended format. Keep the direct file and extension fallback behavior.",
     """from types import SimpleNamespace as NS
import posixpath
dirs={'folder','dir.raw','disk'}
files={'disk.raw','vol/a.img'}
os=NS(path=NS(exists=lambda x:x in dirs|files,isfile=lambda x:x in files,
              basename=posixpath.basename,splitext=posixpath.splitext))
""", """self.assertEqual(fn('folder','raw'),('folder',None))""",
     """self.assertEqual(fn('dir','raw'),('dir',None))
self.assertEqual(fn('vol/a.img','raw'),('a','vol/a.img'))
self.assertEqual(fn('missing','raw'),('missing',None))"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] == "faker":
        case = (*case[:3], "TypeError:", *case[4:])
    for files in (old, new):
        # Retain the target and loader. Bound other modules deterministically.
        for name in sorted(set(files) - {case[4], "tests/fixture_loader.py"})[198:]:
            del files[name]
    return case, old, new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    parser.add_argument("--attempts", type=int, choices=[3, 4], default=3)
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        # Guard an additional behavior that the newer release itself fails.
        # Score both SDKs against the same stricter withheld suite.
        for i, (case, old, new) in enumerate(rows):
            if case[0] == "openstackSDK":
                guard = "\nself.assertEqual(fn('disk','raw'),('disk','disk.raw'))"
                rows[i] = ((*case[:-1], case[-1] + guard), old, new)
        scores = [evaluate(c, old, old[c[4]], args.model, evidence=True, automatic=True, attempts=args.attempts)
                  for c, old, _ in rows]
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
