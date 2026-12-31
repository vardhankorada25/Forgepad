"""Keep the whole target file. Isolate optional imports inside Python WASI."""
import argparse
from pathlib import Path
import sys

from forgepad import __version__
from forgepad.focus import implementation
from large_check import sources
from multi_check import evaluate
from offline_test import restrict
from paired_check import controls


# This module is written to the guest only. Resolve the current function on
# every invocation so a tested proposal cannot be masked by an old copy.
LOADER = """import ast
import __future__
from pathlib import Path

def load(path, name, context):
    source = Path('/app') / path
    tree = ast.parse(source.read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name][-1:]
    exec(compile(tree, str(source), 'exec', flags=__future__.annotations.compiler_flag), context)
    return context[name]
"""

DATA = [
    ("astroid", ("2.15.0", "e3e4d0ffc2d15d954065579689c36aac57a339a4679a679579af6401db4d3fdb"),
     ("3.3.8", "187ccc0c248bfbba564826c26f070494f7bc964fd286b6d9fff4420e55de828c"),
     "astroid/modutils.py", "_is_python_file",
     "Recognize Python stub files during module discovery while retaining existing extension handling.",
     "", "self.assertTrue(fn('types.pyi'))",
     """for suffix in ('.pyi','.py','.so','.pyd','.pyw'): self.assertTrue(fn('lib/m'+suffix))
for suffix in ('.pyc','.pyo','.pyi.bak','pyi','.txt'): self.assertFalse(fn('m'+suffix))"""),
    ("discord.py", ("2.0.0", "18b06870bdc85d29e0d55f4a4b2abe9d7cdae2b197e23d49f82886ba27ba1aec"),
     ("2.5.0", "8e1e3b3ff5a112a4ab3a615059a285238eea34edff6de8737db6e1f72ea05195"),
     "discord/components.py", "_component_factory",
     "Support select menu component types 5 through 8 without changing existing component dispatch.",
     """def maker(kind):
    return lambda data: (kind, data)
ActionRow, Button, SelectMenu, TextInput = map(maker, ('row','button','menu','input'))
""", "self.assertEqual(fn({'type':5}), ('menu',{'type':5}))",
     """for i, kind in enumerate(('row','button','menu','input','menu','menu','menu','menu'),1):
    data={'type':i, 'label':'x'}
    self.assertEqual(fn(data),(kind,data))
self.assertIsNone(fn({'type':9}))"""),
    ("pylint", ("2.15.0", "4b124affc198b7f7c9b5f9ab690d85db48282a025ef9333f51d2d7281b92a6c3"),
     ("3.3.7", "43860aafefce92fca4cf6b61fe199cdc5ae54ea28f9bf4cd49de267b5195803d"),
     "pylint/config/utils.py", "_parse_rich_type_value",
     "Always produce text for a compiled regex, including byte patterns. Preserve existing string formatting.",
     "import re\n", """self.assertEqual(fn(re.compile(b"abc")), "b'abc'")""",
     """self.assertEqual(fn(re.compile(b'x+')), "b'x+'")
self.assertEqual(fn([re.compile(b'y'),re.compile('z')]),"b'y',z")
self.assertEqual(fn({'name':3}), 'name:3')
self.assertEqual(fn((1,2)), '1,2')"""),
    ("rdflib", ("6.0.0", "bb24f0058070d5843503e15b37c597bc3858d328d11acd9476efad3aa62f555d"),
     ("7.1.3", "5402310a9f0f3c07d453d73fd0ad6ba35616286fe95d3670db2b725f3f539673"),
     "rdflib/plugins/sparql/operators.py", "Builtin_ENCODE_FOR_URI",
     "Encode reserved URI characters including path separators in SPARQL URI components.",
     """from urllib.parse import quote
from types import SimpleNamespace as E
string = Literal = str
""", "self.assertEqual(fn(E(arg='a/b'),None),'a%2Fb')",
     """self.assertEqual(fn(E(arg='/x y?z'),None),'%2Fx%20y%3Fz')
self.assertEqual(fn(E(arg='é&~'),None),'%C3%A9%26~')
self.assertEqual(fn(E(arg=''),None),'')"""),
]


def prepare(row, cache):
    name, before, after, path, symbol, task, setup, visible, withheld = row
    prefix = setup + f"from fixture_loader import load\nfn = load({path!r}, {symbol!r}, dict(locals()))\n"
    case = (name, before, after, "AssertionError:", path, symbol, None, task,
            prefix + visible, prefix + withheld)
    snapshots = []
    for release in (before, after):
        files = sources(name, release, cache)
        implementation(files[path], symbol)
        files["tests/fixture_loader.py"] = LOADER
        snapshots.append(files)
    return case, *snapshots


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
