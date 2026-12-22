"""Historical function repairs with independent regression assertions."""
import argparse
from pathlib import Path
import sys

from historical_check import extract, run
from offline_test import restrict


CASES = [
    ('starlette', 'starlette/routing.py', 'get_name',
     ('0.27.0', '918416370e846586541235ccd38a474c08b80443ed31c578a418e2209b3eef91'),
     ('0.47.2', 'c5847e96134e5c5371ee9fac6fdf1a67336d5815e09eb2a01fdb57a351ef915b'),
     """import inspect
class Route:
    def __call__(self):
        return None
""",
     'Prefer an endpoint instance attribute __name__ when present. Fall back to the class name if missing.',
     """route = Route()
route.__name__ = 'index'
self.assertEqual(f(route), 'index')""",
     """route = Route()
self.assertEqual(f(route), 'Route')
self.assertEqual(f(Route), 'Route')
self.assertEqual(f(f), 'get_name')
route.__name__ = ''
self.assertEqual(f(route), '')"""),
    ('pytest', '_pytest/pathlib.py', 'absolutepath',
     ('7.4.0', '78bf16451a2eb8c7a2ea98e32dc119fd2aa758f1d5d66dbf0a59d69a3969df32'),
     ('8.4.1', '539c70ba6fcead8e78eebbf1115e8b589e7565830d7d006a8723f19ac8a0afb7'),
     """import os
from pathlib import Path
class Virtual:
    def __init__(self, name):
        self.name = name
    def __str__(self):
        return 'display'
    def __fspath__(self):
        return self.name
""",
     'Support PathLike objects with distinct display text. Use the filesystem path for absolute path normalization.',
     """self.assertEqual(f(Virtual('/app/item')), Path('/app/item'))""",
     """self.assertEqual(f('/app/a/../b'), Path('/app/b'))
self.assertEqual(f(Path('/app/ok')), Path('/app/ok'))
self.assertEqual(f(Virtual('/app/space here/../end')), Path('/app/end'))"""),
    ('httpx', 'httpx/_utils.py', 'get_environment_proxies',
     ('0.24.1', '06781eb9ac53cde990577af654bd990a4949de37a28bdb4a230d434f3a30b9bd'),
     ('0.28.1', 'd909fcccc110f8c7faf814ca82a9a4d816bc5a6dbfea25d6591d6985b8ba59ad'),
     """import ipaddress
config = {}
def getproxies():
    return config.copy()
def is_ipv4_hostname(host):
    try:
        return ipaddress.ip_address(host).version == 4
    except ValueError:
        return False
def is_ipv6_hostname(host):
    try:
        return ipaddress.ip_address(host).version == 6
    except ValueError:
        return False
""",
     'Preserve NO_PROXY URLs with an explicit scheme as exact keys. Keep wildcard prefixes for bare domains.',
     """config['no'] = 'https://example.test'
self.assertEqual(f(), {'https://example.test': None})""",
     """config.update(http='relay', no='localhost,127.0.0.1,::1,site.test, http://x.test:80')
self.assertEqual(f(), {'http://': 'http://relay', 'all://localhost': None,
    'all://127.0.0.1': None, 'all://[::1]': None, 'all://*site.test': None,
    'http://x.test:80': None})
config['no'] = '*'
self.assertEqual(f(), {})"""),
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
