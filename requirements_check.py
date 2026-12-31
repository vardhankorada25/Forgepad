"""Three-attempt complete-module set. Use identical fixtures for installed SDK comparisons."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ("setuptools", ('65.0.0', 'fe9a97f68b064a6ddd4bacfb0b4b93a4c65a556d97ce906255540439d0c35cef'), ('78.1.0', '3e386e96793c8702ae83d17b853fb93d3e09ef82ec62722e61da5cd22376dcd8'),
     "setuptools/config/_apply_pyprojecttoml.py", "_load_ep",
     "Skip deprecated entry points whose value begins with wheel.bdist_wheel. Return None without loading them. Preserve normal loading and error handling.",
     """class Entry:
    name='build'
    def __init__(self, value): self.value=value; self.calls=0
    def load(self):
        self.calls+=1
        return int
""", """self.assertIsNone(fn(Entry('wheel.bdist_wheel:bdist_wheel')))""",
     """e=Entry('wheel.bdist_wheel.legacy')
self.assertIsNone(fn(e))
self.assertEqual(e.calls,0)
for name in ['other.wheel.bdist_wheel','wheel.custom','builder']:
    e=Entry(name)
    self.assertEqual(fn(e),('build',int))
    self.assertEqual(e.calls,1)"""),
    ("hatch", ('1.7.0', 'efc84112fd02ca85b7bab54f5e2ef71393a98dc849eac9aca390504031f8a1a8'), ('1.14.0', 'b12c7a2f4aaf6db7180e35c476e1a2ad4ec7197c20c4332964599424d4918ded'),
     "hatch/utils/network.py", "download_file",
     "Use DEFAULT_TIMEOUT for requests when timeout is omitted. Honor explicit timeouts including None. Preserve streaming.",
     """DEFAULT_TIMEOUT=37
calls=[]
class Fake:
    def open(self, **kwargs): self.data=[]; return self
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def iter_bytes(self,n): return [b'x',b'y']
    def write(self,data): self.data.append(data)
    def stream(self,*args,**kwargs):
        calls.append((args,kwargs))
        return self
httpx=Fake()
streaming_response=httpx.stream
path=Fake()
""", """fn(path,'demo')
self.assertEqual(calls[-1][1].get('timeout'),37)""",
     """for value in [2,None,0]:
    fn(path,'demo',timeout=value)
    self.assertEqual(calls[-1][1],dict(timeout=value))
fn(path,'test',verify=True)
self.assertEqual(calls[-1],(('GET','test'),dict(timeout=37,verify=True)))
self.assertEqual(path.data,[b'x',b'y'])"""),
    ("sanic", ('22.3.0', '25eb97c77f9b1074a828ef53697c438ea116c4edc6f96ef99238888d2a5e53d5'), ('24.6.0', 'e2c6b392e213d85d9843cf27c64e3f2dacb3ec5c31c8c7ade4c404cd3030e994'),
     "sanic/server/socket.py", "bind_socket",
     "The returned server socket must be inheritable for child workers. Mark it inheritable after listening. Keep the existing socket setup.",
     """from ipaddress import ip_address
class Socket:
    AF_INET,AF_INET6,SOL_SOCKET,SO_REUSEADDR=4,6,1,2
    def socket(self,family=None):
        self.events=[family]
        return self
    def setsockopt(self,*args): self.events.append(args)
    def bind(self,addr): self.events.append(addr)
    def listen(self,n): self.events.append(n)
    def set_inheritable(self,value): self.events.append(('inherit',value))
socket=Socket()
""", """self.assertEqual(fn('localhost',50).events[-1],('inherit',True))""",
     """for addr,family in [('::1',6),('127.0.0.1',4),('demo',None)]:
    s=fn(addr,42,backlog=9)
    self.assertEqual(s.events,[family,(1,2,1),(addr,42),9,('inherit',True)])"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    for files in (old, new):
        # Retain the target and loader. Bound other modules deterministically.
        for name in sorted(set(files) - {case[4], "tests/fixture_loader.py"})[348:]:
            del files[name]
    return case, old, new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        scores = [evaluate(c, old, old[c[4]], args.model, evidence=True, automatic=True, attempts=3)
                  for c, old, _ in rows]
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
