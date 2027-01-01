"""Multi-module release comparisons. Wheel code is imported only in WASI."""
import argparse
import io
from pathlib import Path
import sys
import zipfile

from forgepad.core import clean, safe_name
from multi_check import wheel_bytes
from offline_test import restrict
from package_check import check

DATE = "from openpyxl.styles.numbers import is_date_format as f\n"
NUMBER = "from docutils.utils.math.latex2mathml import tex_number as f\n"
DEVELOPMENT = [
    ("openpyxl", ("3.0.10", "0ab6d25d01799f97a9464630abacbb34aafecdcaa0ef3cba6d6b3499867d0355"),
     ("3.1.5", "5282c12b107bffeef825f4617dc029afaf41d0ea60823bbb665ef3079dc79de2"),
     "False is not true", "openpyxl/styles/numbers.py", "is_date_format", None,
     "Match a date code even at the start of the string. Ignore codes preceded by underscore or backslash.",
     DATE + """self.assertTrue(f('d'))
self.assertFalse(f('_m'))
self.assertFalse(f('0.00'))""",
     DATE + r"""self.assertTrue(f('Y'))
self.assertFalse(f('_s'))
self.assertFalse(f(r'\h'))
self.assertTrue(f('0 m'))
self.assertFalse(f('"day"'))
self.assertFalse(f(None))
self.assertFalse(f('0;d'))"""),
    ("docutils", ("0.19", "5e1de4d849fee02c63b040a4a3fd567f4ab104defd8a5511fbbc24a8a017efbc"),
     ("0.22", "4ed966a0e96a0477d852f7af31bdcb3adc049fbb35ccba358c2ea8a03287615e"),
     "Tuples differ", "docutils/utils/math/latex2mathml.py", "tex_number", None,
     "Preserve the entire remainder after a number, including newlines.",
     NUMBER + r"""self.assertEqual(f('12x\ny'), ('12','x\ny'))
self.assertEqual(f('3.14'), ('3.14',''))""",
     NUMBER + r"""self.assertEqual(f('1,234\n\nend'), ('1,234','\n\nend'))
self.assertEqual(f('a\nb'), ('','a\nb'))
self.assertEqual(f('2.\r\n'), ('2','.\r\n'))
self.assertEqual(f(''), ('',''))"""),
]
GRAPH = """from networkx import Graph
from networkx.algorithms.richclub import _compute_rc as f
g = Graph()
"""
CACHE = """from fontTools.ttLib.tables.E_B_D_T_ import _memoize
seen = []
get = _memoize(lambda k: seen.append(k) or k)
"""
HELD = [
    ("networkx", ("3.2", "8b25f564bd28f94ac821c58b04ae1a3109e73b001a7d476e4bb0d00d63706bf8"),
     ("3.5", "0030d386a9a06dee3565298b4a734b68589749a544acbb6c412dc9e2489ec6ec"),
     "IndexError: pop from empty list", "networkx/algorithms/richclub.py", "_compute_rc", None,
     "Return an empty dictionary when the graph has no edges. Preserve connected graph coefficients.",
     GRAPH + """g.add_nodes_from([1,2])
self.assertEqual(f(g), {})
g.add_edge(1,2)
self.assertEqual(f(g), {0: 1.0})""",
     GRAPH + """g.add_nodes_from(range(7))
self.assertEqual(f(g), {})
g.add_edges_from([(0,1),(1,2),(2,0)])
self.assertEqual(f(g), {0: 1.0, 1: 1.0})"""),
    ("fonttools", ("4.39.0", "f5e764e1fd6ad54dfc201ff32af0ba111bcfbe0d05b24540af74c63db4ed6390"),
     ("4.58.0", "c96c36880be2268be409df7b08c5b5dacac1827083461a6bc2cb07b8cbcec1d7"),
     "TypeError: object of type 'int' has no len()", "fontTools/ttLib/tables/E_B_D_T_.py", "_memoize", None,
     "Cache integer keys as well as single-character strings. Keep longer strings uncached.",
     CACHE + """self.assertEqual(get(65), 65)
get(65)
self.assertEqual(seen, [65])""",
     CACHE + """for key in [0, -1, 'b', 'xy', '']:
    get(key)
    get(key)
self.assertEqual(seen, [0, -1, 'b', 'xy', 'xy', '', ''])"""),
]


def sources(name, release, cache):
    prefix = {"yt-dlp": "yt_dlp", "openstackSDK": "openstack", "discord.py": "discord", "azure-cli-core": "azure/cli/core", "google-cloud-bigquery": "google/cloud/bigquery",
              "dbt-core": "dbt", "ansible-core": "ansible", "ipython": "IPython", "fonttools": "fontTools", "robotframework": "robot"}.get(name, name)
    files = {}
    with zipfile.ZipFile(io.BytesIO(wheel_bytes(name, *release, cache))) as archive:
        for path in archive.namelist():
            if not path.startswith(prefix + "/") or "/tests/" in path or not path.endswith(".py"):
                continue
            raw = archive.read(path)
            if len(raw) > 100000 or not safe_name(path):
                continue
            source = raw.decode()
            if clean(source) == source:
                files[path] = source
    # Avoid optional packages and unrelated startup imports.
    if name == "openpyxl":
        files.update(sources("et_xmlfile", ("2.0.0",
            "7a91720bc756843502c3b7504c77b8fe44217c85c537d85037f0f536151b2caa"), cache))
        files["openpyxl/__init__.py"] = "DEBUG = LXML = DEFUSEDXML = False\n"
        files["openpyxl/styles/__init__.py"] = files["openpyxl/utils/__init__.py"] = ""
    if name == "docutils":
        files["docutils/utils/__init__.py"] = ""
    if name == "networkx":
        files["networkx/__init__.py"] = """from networkx.exception import *
def _dispatchable(func=None, **kwargs):
    return func if func is not None else lambda f: f
_dispatch = _dispatchable
def _clear_cache(g):
    if hasattr(g, '__networkx_cache__'):
        g.__networkx_cache__.clear()
from networkx.classes.graph import Graph
from networkx.classes.function import degree_histogram
"""
        files["networkx/classes/__init__.py"] = files["networkx/algorithms/__init__.py"] = ""
        files["networkx/utils/__init__.py"] = (
            "from .misc import *\ndef not_implemented_for(*types): return lambda f: f\n")
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:0.5b")
    parser.add_argument("--project", choices=[c[0] for c in DEVELOPMENT + HELD])
    args = parser.parse_args()
    inputs = [(c, sources(c[0], c[1], args.cache), sources(c[0], c[2], args.cache))
              for c in DEVELOPMENT + HELD if not args.project or args.project == c[0]]
    sys.addaudithook(restrict)
    scores = [check(*row, None if args.controls_only else args.model) for row in inputs]
    print("controls" if args.controls_only else args.model, sum(scores), "/", len(scores))
    raise SystemExit(int(not all(scores)))
