"""Second complete-module set. Use identical fixtures for installed SDK comparisons."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ("kedro", ("0.18.8", "ac45044fa1171389307a7cd054b27e61fbd4bada06543606e223c0ec3fc9a478"),
     ("0.19.10", "7ba3165f2c953ef036a833cd1eab036ae9407ad273f8811c9fcbfd87f517dd34"),
     "kedro/io/core.py", "_local_exists",
     "Check whether the requested path exists. A regular file in an ancestor position does not make the requested path exist.",
     "from pathlib import Path\n", "self.assertFalse(fn('/app/kedro/io/core.py/child'))",
     """self.assertFalse(fn('/app/tests/fixture_loader.py/sub/file'))
self.assertTrue(fn('/app/kedro/io/core.py'))
self.assertTrue(fn('/app/kedro'))
self.assertFalse(fn('/app/nonexistent'))"""),
    ("mitmproxy", ("8.0.0", "da3fe10aee4a256bf3c6c939dbd113f9fcb90f9d6411b43de6a79f0f1feb2c85"),
     ("11.0.2", "95db7b57b21320a0c76e59e1d6644daaa431291cdf89419608301424651199b4"),
     "mitmproxy/utils/typecheck.py", "typespec_to_str",
     "Support collections.abc.Sequence[str] alongside typing.Sequence[str] in type descriptions.",
     """import typing
from collections import abc
def describe(fn, value):
    try: return fn(value)
    except NotImplementedError: return None
""", "self.assertEqual(describe(fn,abc.Sequence[str]), 'sequence of str')",
     """for value in (typing.Sequence[str],abc.Sequence[str]):
    self.assertEqual(describe(fn,value),'sequence of str')
self.assertEqual(fn(typing.Optional[int]),'optional int')
self.assertEqual(fn(bool),'bool')
self.assertRaises(NotImplementedError,fn,dict)"""),
    ("pydicom", ("2.2.0", "f55f236069d7f0445b5d0dcca7e8733ef17c39e87d6e06e0fac7b9a91442e8a9"),
     ("3.0.1", "db32f78b2641bd7972096b8289111ddab01fb221610de8d7afa835eb938adb41"),
     "pydicom/filereader.py", "_at_pixel_data",
     "Also recognize Float Pixel Data (0x7FE00008) and Double Float Pixel Data (0x7FE00009). Retain ordinary pixel data support.",
     "from typing import cast\n", "self.assertTrue(fn(0x7fe00008,'OF',12))",
     """for tag in (0x7fe00008,0x7fe00009,0x7fe00010):
    self.assertIs(fn(tag,None,0), True)
for tag in (0x7fe00007,0x7fe0000a,0x7fe00011,0):
    self.assertIs(fn(tag,'OF',12), False)"""),
    ("scrapy", ("2.8.0", "814b92d71c695628e24e9110273a3bcf34f185c2cfe761662e6cad008b7ba3e5"),
     ("2.13.0", "8ebc28d14e7e603fa29f76d4144c0908398ff51e23b3389e17c62c339adc5ac6"),
     "scrapy/core/spidermw.py", "_isiterable",
     "Accept ordinary iterables and async iterators. Reject async iterables that lack the asynchronous next method.",
     """from pathlib import Path
from collections.abc import Iterable, AsyncIterable
if 'AsyncIterator' in Path('/app/scrapy/core/spidermw.py').read_text().split('def _isiterable')[0]:
    from collections.abc import AsyncIterator
class Stream:
    def __aiter__(self): return self
class Cursor(Stream):
    async def __anext__(self): raise StopAsyncIteration
""", "self.assertFalse(fn(Stream()))",
     """self.assertTrue(fn(Cursor()))
self.assertTrue(fn([]))
self.assertTrue(fn(iter([])))
self.assertFalse(fn(None))
self.assertFalse(fn(Stream()))"""),
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    args = parser.parse_args()
    rows = [prepare(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        scores = [evaluate(c, old, old[c[4]], args.model, evidence=True, automatic=True)
                  for c, old, _ in rows]
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
