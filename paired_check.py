"""Frozen paired evaluation. Only WASI runs upstream or proposed Python."""
import argparse
import ast
import io
from pathlib import Path
import sys
import zipfile

from forgepad import __version__
from forgepad.core import clean
from large_check import sources
from multi_check import evaluate, wheel_bytes, TEST, suite
from offline_test import restrict
from forgepad.wasi import run_snapshot

# Substitute external dependencies without accessing the host.
STUBS = {
    "pip": """import os
from types import SimpleNamespace
sys = SimpleNamespace(platform='darwin')
_appdirs = SimpleNamespace(site_data_dir=lambda app, **kw: app,
                           site_config_dir=lambda app, **kw: app)
""",
    "dbt-core": """def run_cmd(cwd, args, env):
    assert args == ['git', 'rev-parse', 'HEAD'] and env == {'LC_ALL': 'C'}
    return cwd, b''
""",
    "xarray": "",
    "deluge": """class gaierror(Exception): pass
def getaddrinfo(hostname, service):
    if hostname == 'bad': raise gaierror(1, 'invalid')
""",
}
PIP = "import pip._internal.utils.appdirs as dirs\n"
DBT = "from dbt.clients.git import get_current_sha\n"
ARRAY = "from xarray.coding.strings import check_vlen_dtype\nfrom types import SimpleNamespace as D\n"
PORT = "from deluge.ui.hostlist import validate_host_info\n"
CASES = [
    ("pip", ("22.0", "6cb1ea2bd7fda0668e26ae8c3e45188f301a7ef17ff22efe1f70f3643e56a822"),
     ("25.1", "13b4aa0aaad055020a11bec8a1c2a70a2b2d080e12d89b962266029fff0a16ba"),
     "AssertionError:", "pip/_internal/utils/appdirs.py", "site_config_dirs", None,
     "On macOS return individual paths when the data directory lookup yields multiple paths. Preserve other platforms.",
     PIP + "self.assertEqual(dirs.site_config_dirs('one:two'), ['one', 'two'])",
     PIP + """self.assertEqual(dirs.site_config_dirs('a:b:c'), ['a','b','c'])
self.assertEqual(dirs.site_config_dirs('only'), ['only'])
dirs.sys.platform = 'win32'
self.assertEqual(dirs.site_config_dirs('a:b'), ['a:b'])
dirs.sys.platform = 'linux'
self.assertEqual(dirs.site_config_dirs('a:b'), ['a','b','/etc'])"""),
    ("dbt-core", ("1.4.0", "3764ad430eadb57ca0853a46862c5379b26247af903a3cb98f3252b406d7e44d"),
     ("1.9.0", "a4273c242f44d3fdded7a3d412e43e60959f96a659e7e7487d6ec02c9f6729d5"),
     "AssertionError:", "dbt/clients/git.py", "get_current_sha", None,
     "The returned Git revision should contain no surrounding whitespace.",
     DBT + r"self.assertEqual(get_current_sha(b'abc123\n'), 'abc123')",
     DBT + r"""self.assertEqual(get_current_sha(b'  7a9\t\r\n'), '7a9')
self.assertEqual(get_current_sha(b'0abcd'), '0abcd')
self.assertEqual(get_current_sha(b'\n'), '')"""),
    ("xarray", ("2022.12.0", "eaf3e4c0b62faebf7965f272ce76bc2fc1c9d93c2b966a390e929ef082a796dd"),
     ("2025.1.0", "bff8017a47f6092c152c4745307a26adc3e31bfeb1b81abe6a2e62eda99a3687"),
     "AssertionError:", "xarray/coding/strings.py", "check_vlen_dtype", None,
     "Support h5py vlen metadata for object arrays when element_type is absent.",
     ARRAY + "self.assertIs(check_vlen_dtype(D(kind='O', metadata={'vlen': bytes})), bytes)",
     ARRAY + """self.assertIs(check_vlen_dtype(D(kind='O', metadata={'vlen': str})), str)
self.assertIs(check_vlen_dtype(D(kind='O', metadata={'element_type': bytes, 'vlen': str})), bytes)
self.assertIsNone(check_vlen_dtype(D(kind='O', metadata={'element_type': None, 'vlen': str})))
self.assertIsNone(check_vlen_dtype(D(kind='O', metadata=None)))
self.assertIsNone(check_vlen_dtype(D(kind='U', metadata={'vlen': bytes})))"""),
    ("deluge", ("2.1.1", "bb36980283bf4830be4ed0739bccb8fd614f517838e3bfa7df3f4cb1dd1f81ca"),
     ("2.2.0", "5ac4ce734d92a1a0c36a3b89db447967175a986c06e84ec9cc61ca73e88bf0b5"),
     "AssertionError:", "deluge/ui/hostlist.py", "validate_host_info", None,
     "Reject port numbers outside the inclusive range 0 to 65535 with ValueError. Keep hostname and type checks.",
     PORT + """with self.assertRaises(ValueError): validate_host_info('local', 65536)""",
     PORT + """with self.assertRaises(ValueError): validate_host_info('local', -1)
with self.assertRaises(ValueError): validate_host_info('local', '22')
with self.assertRaises(ValueError): validate_host_info('bad', 22)
for value in (0, 22, 65535): self.assertIsNone(validate_host_info('local', value))"""),
]


STUBS.update({
    "azure-cli-core": "",
    "google-cloud-bigquery": """class SchemaField:
    @staticmethod
    def from_api_repr(field):
        return field['name'].upper()
""",
    "sqlalchemy": """class _OpLimit:
    _smallest, _largest = -100, 100
_PRECEDENCE = {'add': 7, 'mul': 8}
def is_natural_self_precedent(op):
    return op == 'add'
""",
})
AZ = "from azure.cli.core.aaz._command_ctx import get_subscription_locations as locations\nfrom types import SimpleNamespace as C\n"
BQ = "from google.cloud.bigquery.schema import _parse_schema_resource as parse\n"
SQL = """from sqlalchemy.sql.operators import is_precedent as precedes
class Op:
    def __init__(self, value):
        self.precedence = value
"""
CASES.extend([
    ("azure-cli-core", ("2.40.0", "02aab3aeecde6bf187a3d40bae02ff23ee2a7133cc452efe75cc9906f3780b7b"),
     ("2.72.0", "4264a86c952bbf06022afa65fa48a00a4d028550f584ef94dabba491ccafe93b"),
     "AttributeError:", "azure/cli/core/aaz/_command_ctx.py", "get_subscription_locations", None,
     "Look up subscription locations using the public CLI context on the command context.",
     AZ + "self.assertEqual(locations(C(cli_ctx=['east'])), ['east'])",
     AZ + """self.assertEqual(locations(C(cli_ctx=['west','north'])), ['west','north'])
self.assertEqual(locations(C(cli_ctx=[], _cli_ctx=['stale'])), [])"""),
    ("google-cloud-bigquery", ("3.4.0", "1dec058c29dc9e5801bf790469400f5509305bf1bfd2259aeaa30e786a4a42ec"),
     ("3.30.0", "f4d28d846a727f20569c9b2d2f4fa703242daadcb2ec4240905aa485ba461877"),
     "AttributeError:", "google/cloud/bigquery/schema.py", "_parse_schema_resource", None,
     "Parse bare lists of field descriptions as well as schema mappings. Preserve field conversion.",
     BQ + "self.assertEqual(parse([{'name':'city'}]), ['CITY'])",
     BQ + """self.assertEqual(parse([{'name':'a'}, {'name':'b'}]), ['A','B'])
self.assertEqual(parse({'fields':[{'name':'c'}]}), ['C'])
self.assertEqual(parse({}), [])
self.assertEqual(parse([]), [])"""),
    ("sqlalchemy", ("2.0.0", "192210daec1062e93fcc732de0c602c4b58097257c56874baa6e491849e82ceb"),
     ("2.0.40", "32587e2e1e359276957e6fe5dad089758bc042a971a8a09ae8ecf7a8fe23d07a"),
     "AssertionError:", "sqlalchemy/sql/operators.py", "is_precedent", None,
     "Every custom operator takes precedence when the opposing operator is absent. Preserve ordinary comparisons.",
     SQL + "self.assertTrue(precedes(Op(101), None))",
     SQL + """self.assertTrue(precedes(Op(500), None))
self.assertFalse(precedes(Op(200), Op(120)))
self.assertTrue(precedes('add','mul'))
self.assertFalse(precedes('add','add'))"""),
])


def snapshot(case, index, cache):
    name, path = case[0], case[4]
    files = sources(name, case[index], cache)
    parts = path.split("/")[:-1]
    for i in range(1, len(parts)+1):
        files["/".join(parts[:i]) + "/__init__.py"] = ""
    source = files.get(path)
    if source is None:
        with zipfile.ZipFile(io.BytesIO(wheel_bytes(name, *case[index], cache))) as z:
            if z.getinfo(path).file_size > 300000:
                raise ValueError("Unexpected target size")
            source = z.read(path).decode()
    node, = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == case[5]]
    text = ast.get_source_segment(source, node)
    if node.decorator_list or clean(text) != text:
        raise ValueError("Unsupported function")
    files[path] = "from __future__ import annotations\n" + STUBS[name] + text + "\n"
    if name == "azure-cli-core":
        files["azure/cli/core/commands/__init__.py"] = ""
        files["azure/cli/core/commands/parameters.py"] = "def get_subscription_locations(ctx): return list(ctx)\n"
    return files


def controls(c, old, new):
    for hidden in (False, True):
        for files, failing in ((old, True), (new, False)):
            counts = []
            issue = run_snapshot({**files, TEST: suite(c, hidden)}, 90,
                                 report=lambda n, skips: counts.append(n - skips))
            if counts != [1] or (c[3] not in (issue or "") if failing else issue is not None):
                raise RuntimeError(f"{c[0]} invalid controls {counts} {issue}")
    print(c[0], len(old), "modules", sum(len(x.encode()) for x in old.values()), "bytes, controls passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    parser.add_argument("--project", choices=list(STUBS))
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--round", choices=["first", "second"])
    parser.add_argument("--larger-retry", action="store_true")
    parser.add_argument("--automatic", action="store_true")
    args = parser.parse_args()
    if args.automatic and args.baseline:
        parser.error("Automatic detection requires the current SDK")
    if args.larger_retry and args.model != "qwen2.5-coder:0.5b":
        parser.error("--larger-retry requires --model qwen2.5-coder:0.5b")
    cases = CASES[:4] if args.round == "first" else CASES[4:] if args.round == "second" else CASES
    rows = [(c, snapshot(c, 1, args.cache), snapshot(c, 2, args.cache))
            for c in cases if not args.project or c[0] == args.project]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        results = [evaluate(c, old, old[c[4]], args.model, evidence=not args.baseline, larger=args.larger_retry,
                            automatic=args.automatic)
                   for c, old, _ in rows]
        print(args.model, sum(results), "/", len(results))
        raise SystemExit(int(not all(results)))
