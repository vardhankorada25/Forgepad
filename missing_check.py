"""Historical empty-input regressions. Import third-party code only in WASI."""
import argparse
from pathlib import Path
import sys

from large_check import sources
from offline_test import restrict
from package_check import check

LEAF = """from jedi.parser_utils import cut_value_at_position as cut
from types import SimpleNamespace
leaf = SimpleNamespace(line=4, column=2, value='abc\\ndef')
"""
BOOL = "from pipenv.utils.shell import env_to_bool as parse\n"
ENCODE = "from robot.utils.encoding import console_encode as encode\n"
BOOLEAN = "from poetry.config.config import boolean_normalizer as normalize\n"
CASES = [
    ("poetry", ("1.4.0", "f88a7a812a5d8c1f5a378e0924f898926b2ac10c3b5c03f7282f2182f90d8507"),
     ("2.1.1", "1d433880bd5b401327ddee789ccfe9ff197bf3b0cd240f0bc7cc99c84d14b16c"),
     "AssertionError: False is not true", "poetry/config/config.py", "boolean_normalizer", None,
     "Ignore case when recognizing true. Keep the existing numeric options.",
     BOOLEAN + """self.assertTrue(normalize('TRUE'))
self.assertFalse(normalize('0'))""",
     BOOLEAN + """self.assertTrue(normalize('tRuE'))
self.assertTrue(normalize('1'))
for value in ('0', 'false', 'FALSE', 'yes', '', ' true '):
    self.assertFalse(normalize(value))"""),
    ("robotframework", ("5.0", "ee912636885e2dc4bcf4ec1d5b3ac2a5b81cadfcfedf4a169bd4ad6576ff8f53"),
     ("7.2.2", "1cb4ec69d52aae515bf6037cee66a2a2d8dc3256368081c0f4b3d4578d40904e"),
     "AssertionError:", "robot/utils/encoding.py", "console_encode", None,
     "Ignore case when comparing the encoding with UTF-8. Preserve the input text unless bytes are requested.",
     ENCODE + r"""self.assertEqual(encode('a\ud800', 'utf-8'), 'a\ud800')
self.assertEqual(encode('test', 'ascii'), 'test')""",
     ENCODE + r"""self.assertEqual(encode('\udcff', 'UtF-8'), '\udcff')
self.assertEqual(encode('\udcff', 'utf-8', force=True), b'?')
self.assertEqual(encode('\u03bb', 'ascii'), '?')
self.assertEqual(encode('x', 'UTF-8'), 'x')"""),
    ("jedi", ("0.17.0", "cd60c93b71944d628ccac47df9a60fec53150de53d42dc10a7fc4b5ba6aae798"),
     ("0.19.2", "a8ef22bde8490f57fe5c7681a3c83cb58874daf72b4784de3cce5b6ef6edb5b9"),
     "IndexError: list index out of range", "jedi/parser_utils.py", "cut_value_at_position", None,
     "Return an empty string when there are no lines to cut. Preserve ordinary text slices.",
     LEAF + """self.assertEqual(cut(leaf, (3, 0)), '')
self.assertEqual(cut(leaf, (4, 4)), 'ab')""",
     LEAF + r"""self.assertEqual(cut(leaf, (5, 1)), 'abc\nd')
leaf.line = 9
leaf.value = 'hello'
self.assertEqual(cut(leaf, (8, 7)), '')
self.assertEqual(cut(leaf, (9, 5)), 'hel')"""),
    ("pipenv", ("2022.12.19", "eed9c479d918a809deec23a4136f2b66091f035c849012acca3a9898d5f0938f"),
     ("2025.0.2", "f26dc0352f3fb167c3897a66a5d8c9ab81dd52a836a48630712e1e5a06840ebf"),
     "ValueError: Value is not a valid boolean-like: None", "pipenv/utils/shell.py", "env_to_bool", None,
     "Return False for None. Keep rejecting invalid strings and preserve recognized Boolean values.",
     BOOL + """self.assertIs(parse(None), False)
self.assertIs(parse('yes'), True)""",
     BOOL + """for value in (True, False):
    self.assertIs(parse(value), value)
for value in ('Off', '0', 'NO'):
    self.assertIs(parse(value), False)
for value in ('', 'other', 0):
    self.assertRaises(ValueError, parse, value)
self.assertIs(parse(None), False)"""),
]


def snapshot(case, index, cache):
    files = sources(case[0], case[index], cache)
    # Limit initialization to dependencies used by the target.
    if case[0] == "poetry":
        files.update({
            "poetry/__init__.py": "",
            "poetry/config/__init__.py": "",
            "poetry/config/dict_config_source.py": "DictConfigSource = dict\n",
            "poetry/config/file_config_source.py": "FileConfigSource = None\n",
            "poetry/locations.py": "from pathlib import Path\nCONFIG_DIR = DEFAULT_CACHE_DIR = Path('.')\ndef data_dir(): return CONFIG_DIR\n",
            "poetry/core/__init__.py": "",
            "poetry/core/toml.py": "TOMLFile = None\n",
            "poetry/toml/__init__.py": "TOMLFile = None\n",
            "packaging/__init__.py": "",
            "packaging/utils.py": "NormalizedName = str\ncanonicalize_name = str.lower\n",
        })
    elif case[0] == "robotframework":
        files.update({
            "robot/__init__.py": "",
            "robot/utils/__init__.py": "",
            "robot/utils/encodingsniffer.py": "def get_console_encoding(): return 'UTF-8'\nget_system_encoding = get_console_encoding\n",
            "robot/utils/misc.py": "isatty = None\n",
            "robot/utils/robottypes.py": "def is_string(s): return isinstance(s, str)\n",
            "robot/utils/unic.py": "safe_str = str\n",
        })
    elif case[0] == "jedi":
        parso = [None, ("0.7.1", "97218d9159b2520ff45eb78028ba8b50d2bc61dcc062a9682666f2dc4bd331ea"),
                 ("0.8.4", "a418670a20291dacd2dddc80c377c5c3791378ee1e8d12bffc35420643d43f18")]
        files.update(sources("parso", parso[index], cache))
        files["jedi/__init__.py"] = ""
        files["jedi/_compatibility.py"] = "from ast import literal_eval\nforce_unicode = str\n"
        files["parso/__init__.py"] = "from .utils import split_lines\n"
        files["parso/cache.py"] = "parser_cache = {}\n"
        files["parso/python/tree.py"] = ""
    else:
        files.update({
            "pipenv/__init__.py": "",
            "pipenv/utils/__init__.py": "err = None\n",
            "pipenv/utils/fileutils.py": "normalize_drive = None\n",
            "pipenv/utils/processes.py": "subprocess_run = None\n",
            "pipenv/vendor/__init__.py": "click = None\n",
            "pipenv/vendor/pythonfinder/__init__.py": "",
            "pipenv/vendor/pythonfinder/utils.py": "ensure_path = parse_python_version = None\n",
        })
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
