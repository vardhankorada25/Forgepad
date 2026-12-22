"""Historical function repairs with independent regression assertions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('rich', 'rich/cells.py', 'set_cell_size',
     ('12.0.0', 'fdcd2f8d416e152bcf35c659987038d1ae5a7bd336e821ca7551858a4c7e38a9'),
     ('14.1.0', '536f5f1785986d6dbdea3c75205c473f970777b4a0d6c6dd1b696aa05a3fa04f'),
     """def _is_single_cell_widths(text):
    return text.isascii()
calls = 0
def cell_len(text):
    global calls
    calls += 1
    if calls > 40:
        raise AssertionError("width search stalled")
    return sum(1 if ch.isascii() else 2 for ch in text)
""",
     'For wide text return an empty string for negative widths as well as zero. Preserve padding and truncation.',
     r"""self.assertEqual(f('\u754c', -1), '')""",
     r"""self.assertEqual(f('a\u754c', -3), '')
self.assertEqual(f('\u754c', 0), '')
self.assertEqual(f('\u754c', 1), ' ')
self.assertEqual(f('\u754c', 3), '\u754c ')
self.assertEqual(f('abcd', 2), 'ab')"""),
    ('pytest', '_pytest/assertion/rewrite.py', 'try_makedirs',
     ('7.4.0', '78bf16451a2eb8c7a2ea98e32dc119fd2aa758f1d5d66dbf0a59d69a3969df32'),
     ('8.4.1', '539c70ba6fcead8e78eebbf1115e8b589e7565830d7d006a8723f19ac8a0afb7'),
     """import errno
class os:
    @staticmethod
    def makedirs(path, exist_ok):
        if path:
            raise OSError(path, 'simulated filesystem error')
""",
     'Treat ENOSYS like EROFS when creating the cache directory. Propagate unrelated OS errors.',
     """self.assertIs(f(errno.ENOSYS), False)""",
     """self.assertIs(f(0), True)
self.assertIs(f(errno.EROFS), False)
with self.assertRaises(OSError):
    f(errno.EIO)
self.assertIs(f(errno.ENOSYS), False)"""),
    ('rich', 'rich/markup.py', 'escape',
     ('12.0.0', 'fdcd2f8d416e152bcf35c659987038d1ae5a7bd336e821ca7551858a4c7e38a9'),
     ('14.1.0', '536f5f1785986d6dbdea3c75205c473f970777b4a0d6c6dd1b696aa05a3fa04f'),
     "import re\n",
     'Double a single trailing backslash in escaped markup. Preserve existing pairs and tag escaping.',
     r"""self.assertEqual(f('text\\'), 'text\\\\')""",
     r"""self.assertEqual(f('ab\\\\'), 'ab\\\\')
self.assertEqual(f('a\\b'), 'a\\b')
self.assertEqual(f(''), '')
self.assertEqual(f('[bold]\\'), '\\[bold]\\\\')"""),
]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--retry-larger-local", action="store_true")
    parser.add_argument("--group", choices=("development", "markup", "all"), default="all")
    args = parser.parse_args()
    if args.group == "development":
        CASES = CASES[:2]
    elif args.group == "markup":
        CASES = CASES[2:]
    inputs = [(c, extract(c, c[3], args.cache), extract(c, c[4], args.cache)) for c in CASES]
    sys.addaudithook(restrict)
    scores = [run(*row, None if args.controls_only else args.model,
                  retry_larger_local=args.retry_larger_local) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
