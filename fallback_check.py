"""Historical stream, terminal and decoder behavior. No injected defects."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ("click", "click/_compat.py", "_make_cached_stream_func",
     ("8.1.0", "19a4baa64da924c5e0cd889aba8e947f280309f1a2ce0947a3e3a7bcb7cc72d6"),
     ("8.1.8", "63c132bbbed01578a06712a2d1f497bb62d9c1c0d329b7903a866228027263b2"),
     "from weakref import WeakKeyDictionary\n",
     "If the source stream is None, return None without calling the wrapper. Keep caching working streams.",
     """get = f(lambda: None, lambda: 'wrapped')
self.assertIsNone(get())""",
     """class Stream: pass
live = Stream()
source = [live]
calls = []
def wrap():
    calls.append(1)
    return object()
get = f(lambda: source[0], wrap)
first = get()
self.assertIsNotNone(first)
source[0] = None
self.assertIsNone(get())
source[0] = live
self.assertIs(get(), first)
self.assertEqual(calls, [1])"""),
    ("tqdm", "tqdm/utils.py", "_screen_shape_linux",
     ("4.60.0", "daec693491c52e9498632dfbe9ccfc4882a557f5fa08982db1b4d3adbe0887c3"),
     ("4.67.1", "26445eca388f82e72884e0d580d5464cd801a3ea01e63e5601bdff9ba6a48de2"),
     "import os\n",
     "On ImportError return a pair of missing dimensions so the caller can unpack the result.",
     """import sys
sys.modules['fcntl'] = None
self.assertEqual(f(None), (None, None))""",
     """import sys, types
sys.modules['fcntl'] = types.SimpleNamespace(ioctl=lambda *a: b'\\x02\\x00\\x03\\x00' + bytes(4))
sys.modules['termios'] = types.SimpleNamespace(TIOCGWINSZ=1)
self.assertEqual(f(0), (3, 2))
sys.modules['termios'] = None
cols, rows = f(1)
self.assertIsNone(cols)
self.assertIsNone(rows)"""),
    ("urllib3", "urllib3/response.py", "_get_decoder",
     ("2.0.0", "8f7f917bc6ff1c021c4b7b677229c455a7612878748581f6de39fd45e4fa21ae"),
     ("2.2.3", "ca899ca043dcb1bafa3e262d73aa25c465bfb49e0bd9dd5d59f1d0acba2f8fac"),
     """brotli = zstd = None
HAS_ZSTD = False
class GzipDecoder: pass
class DeflateDecoder: pass
def MultiDecoder(mode): return mode
""",
     "Treat x-gzip as an alias for gzip without changing other decoder choices.",
     """self.assertIsInstance(f('x-gzip'), GzipDecoder)
self.assertIsInstance(f('gzip'), GzipDecoder)""",
     """self.assertIsInstance(f('deflate'), DeflateDecoder)
self.assertIsInstance(f('not-gzip'), DeflateDecoder)
self.assertEqual(f('x-gzip,br'), 'x-gzip,br')
self.assertIs(type(f('x-gzip')), type(f('gzip')))
self.assertIsInstance(f('gzip'), GzipDecoder)""")
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    inputs = [(c, extract(c, c[3], args.cache), extract(c, c[4], args.cache)) for c in CASES]
    sys.addaudithook(restrict)
    scores = [run(*row, None if args.controls_only else args.model) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
