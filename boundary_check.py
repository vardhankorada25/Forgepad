"""Historical input handling regressions in three published distributions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ("requests", "requests/utils.py", "super_len",
     ('2.31.0', '58cd2187c01e70e6e26505bca751777aa9f2ee0b7f4300988b709f44e013003f'),
     ('2.32.5', '2462f94637a34fd532264295e186976db0f5d453d1cdd31473c85a6a161affb6'),
     "import io, os, warnings\nis_urllib3_1 = False\n",
     "Count the UTF-8 byte length of text for urllib3 2.x. Preserve streams and binary data.",
     r"""self.assertEqual(f('caf\u00e9'), 5)""",
     r"""import io
self.assertEqual(f('\U0001f680'), 4)
self.assertEqual(f(b'\xff'), 1)
self.assertEqual(f(''), 0)
fp = io.BytesIO(b'abcde')
fp.seek(2)
self.assertEqual(f(fp), 3)
self.assertEqual(fp.tell(), 2)"""),
    ("idna", "idna/core.py", "decode",
     ('3.3', '84d9dd047ffa80596e0f246e2eab0b391788b0503584e8945f2368256d2735ff'),
     ('3.10', '946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3'),
     "import re\n_unicode_dots_re = re.compile(r'\\.')\nclass IDNAError(Exception): pass\ndef ulabel(label): return label\n",
     "Accept memoryview input like other ASCII byte buffers. Preserve normal strings and errors.",
     """try:
    value = f(memoryview(b'a.b'))
except TypeError:
    self.fail('memoryview input rejected')
self.assertEqual(value, 'a.b')""",
     r"""self.assertEqual(f('example.'), 'example.')
self.assertEqual(f(bytearray(b'a.b')), 'a.b')
self.assertEqual(f(memoryview(b'abc.')[1:], strict=True), 'bc.')
with self.assertRaises(IDNAError):
    f(memoryview(b'\xff'))"""),
    ("flask", "flask/cli.py", "find_app_by_string",
     ('2.3.0', '99a4889167c86fe57c4036825ebc77dc5dc3241bf0d80ea80ca941587d0d6a52'),
     ('3.0.3', '34e815dfaa43340d1d15a5c3a02b8476004037eb4840b34910c6e21679d288f3'),
     """import ast, inspect, types, sys
__package__ = __name__
class Flask: pass
class NoAppException(Exception): pass
def _called_with_wrong_args(fn): return False
def build(*args, **kwargs):
    app = Flask()
    app.data = args, kwargs
    return app
module = types.SimpleNamespace(build=build)
""",
     "Ignore unnamed keyword entries in factory calls. Keep literal positional and named arguments.",
     """try:
    value = f(module, "build(**{})")
except TypeError:
    self.fail('unnamed keyword was forwarded')
self.assertEqual(value.data, ((), {}))""",
     """self.assertEqual(f(module, "build(2, a=3, **{'x': 1})").data, ((2,), {'a': 3}))
self.assertEqual(f(module, "build(a=False)").data, ((), {'a': False}))
with self.assertRaises(NoAppException):
    f(module, "build(a=other)")""")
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
