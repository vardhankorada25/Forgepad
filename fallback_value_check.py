"""Historical function repairs with independent regression assertions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('pydash', 'pydash/helpers.py', 'getargcount',
     ('7.0.0', '65eec35f3be7addcdadf6d1e3c20af77a4db966c2eed08c6eddb19092559e148'),
     ('8.0.5', 'b2625f8981862e19911daa07f80ed47b315ce20d9b5eb57aaf97aaf570c3892f'),
     'class Cached:\n    def __init__(self, count): self._argcount = count\n',
     'Use maxargs when the cached attribute is None. Preserve zero counts.',
     """self.assertEqual(f(Cached(None), 3), 3)
self.assertEqual(f(Cached(0), 3), 0)""",
     """self.assertEqual(f(Cached(None), 7), 7)
self.assertEqual(f(Cached(5), 2), 5)
self.assertEqual(f(Cached(0), 9), 0)
self.assertEqual(f(int, 9), 1)"""),
    ('packaging', 'packaging/tags.py', '_normalize_string',
     ('23.0', '714ac14496c3e68c99c29b00845f7a2b85f3bb6f1078fd9f72fd20f0570002b2'),
     ('25.0', '29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484'),
     '', 'Normalize spaces in platform tags the same way as dots and hyphens.',
     """self.assertEqual(f('OS X-1.0'), 'OS_X_1_0')""",
     """self.assertEqual(f(' a  b '), '_a__b_')
self.assertEqual(f('a.b-c_d'), 'a_b_c_d')
self.assertEqual(f('a\\tb'), 'a\\tb')
self.assertEqual(f(''), '')"""),
    ('django', 'django/utils/translation/trans_null.py', 'get_language_from_request',
     ('4.2', 'ad33ed68db9398f5dfb33282704925bce044bef4261cd4fb59e4e7f9ae505a78'),
     ('4.2.23', 'dafbfaf52c2f289bd65f4ab935791cb4fb9a198f2a5ba9faf35d7338a77e9803'),
     "class settings:\n    LANGUAGE_CODE = 'es'\n",
     'Return the configured settings.LANGUAGE_CODE when translation is disabled.',
     """self.assertEqual(f(object()), 'es')""",
     """settings.LANGUAGE_CODE = 'pt-br'
self.assertEqual(f(None, check_path=True), 'pt-br')
settings.LANGUAGE_CODE = 'ja'
self.assertEqual(f({}, False), 'ja')"""),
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
