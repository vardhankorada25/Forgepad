"""Historical Python release comparisons, executed only inside WASI."""
import argparse
from pathlib import Path
import sys

from large_check import sources
from offline_test import restrict
from package_check import check

MAGIC = "from IPython.core.inputtransformer2 import cell_magic as convert\n"
SHORT = "from ansible.__main__ import _short_name as short\n"
DOCUMENT = "from moto.apigateway.utils import deserialize_body as parse\n"
CASES = [
    ("moto", ("4.0.0", "82d590021a7ef2bdbd83ee74a01b2ecc65c216915d117d7ae88778b79f81887c"),
     ("5.0.0", "1d01de681da1453335ec09ba43db521e577cbd58d25ddfb61e5965534b8be539"),
     "AssertionError:", "moto/apigateway/utils.py", "deserialize_body", None,
     "Return an empty dictionary for documents missing both openapi and swagger. Preserve recognized documents.",
     DOCUMENT + """self.assertEqual(parse('{}'), {})
self.assertEqual(parse('{"swagger":"2.0"}'), {"swagger":"2.0"})""",
     DOCUMENT + """self.assertEqual(parse('{"paths":{}}'), {})
self.assertEqual(parse('{"openapi":"3.0","paths":{}}'), {"openapi":"3.0","paths":{}})
self.assertEqual(parse('{"swagger":null}'), {"swagger":None})
self.assertIsNot(parse('{}'), parse('{}'))"""),
    ("ansible-core", ("2.13.0", "726196c529fe536f8ad83a30aa48b59dd3fcacc3e5d3b3c3392212f7a27e7262"),
     ("2.18.0", "d28818df3741d6cd744dab5e4ff9c658daa94ba71c8e15a12dbe9eeab30a658f"),
     "AssertionError:", "ansible/__main__.py", "_short_name", None,
     "Remove ansible- only as a prefix. Preserve the subsequent ansible to adhoc replacement.",
     SHORT + """self.assertEqual(short('ansible-ansible-test'), 'adhoc-test')
self.assertEqual(short('ansible-playbook'), 'playbook')""",
     SHORT + """self.assertEqual(short('my-ansible-tool'), 'my-adhoc-tool')
self.assertEqual(short('ansible'), 'adhoc')
self.assertEqual(short('ansible-'), '')
self.assertEqual(short('other'), 'other')"""),
    ("ipython", ("7.16.0", "27a9c6e0071ad4e8ffb299e31d139b79a405685cb7e551bd32e72279396c2f2f"),
     ("8.34.0", "0419883fa46e0baa182c5d50ebb8d6b49df1889fdb70750ad6d8cfe678eda6e3"),
     "AssertionError:", "IPython/core/inputtransformer2.py", "cell_magic", None,
     "Strip trailing whitespace from the magic header. Preserve its last character when no newline is present.",
     MAGIC + r"""self.assertEqual(convert(['%%time']), ["get_ipython().run_cell_magic('time', '', '')\n"])
self.assertEqual(convert(['a']), ['a'])""",
     MAGIC + r"""self.assertEqual(convert(['%%bash -x  \r\n', 'echo\n']), ["get_ipython().run_cell_magic('bash', '-x', 'echo\\n')\n"])
self.assertEqual(convert(['%%abc?']), ['%%abc?'])
self.assertEqual(convert(['%%run x']), ["get_ipython().run_cell_magic('run', 'x', '')\n"])"""),
]


def snapshot(case, index, cache):
    files = sources(case[0], case[index], cache)
    if case[0] == "moto":
        for package in ("moto", "moto/apigateway", "moto/moto_api"):
            files[package + "/__init__.py"] = ""
        files["moto/moto_api/_internal/__init__.py"] = "mock_random = None\n"
        files["yaml.py"] = "# JSON fixtures only. Any YAML fallback must fail.\n"
    if case[0] == "ansible-core":
        files = {k: v for k, v in files.items() if not k.startswith("ansible/modules/")}
        files["ansible/__init__.py"] = ""
    if case[0] == "ipython":
        files.setdefault("IPython/utils/tokenutil.py", "")
        for package in ("IPython", "IPython/core", "IPython/utils"):
            files[package + "/__init__.py"] = ""
    assert case[4] in files
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--project", choices=[c[0] for c in CASES])
    args = parser.parse_args()
    rows = [(c, snapshot(c, 1, args.cache), snapshot(c, 2, args.cache))
            for c in CASES if not args.project or args.project == c[0]]
    sys.addaudithook(restrict)
    scores = [check(*row, None if args.controls_only else args.model) for row in rows]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
