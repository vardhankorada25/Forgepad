"""Fresh cross-file localization cases. No project imports on the host."""
import argparse
from pathlib import Path
import tempfile
import uuid
import shutil

from forgepad import Client
from multi_check import load, TEST, suite
from offline_test import restrict
import sys

CASES = [
    ("packaging", "24.2", "09abb1bccd265c01f4a3aa3f7a7db064b36514d2cba19a2f694fe6150451a759",
     ("packaging/_parser.py", "packaging/_tokenizer.py", "packaging/licenses/__init__.py",
      "packaging/licenses/_spdx.py"),
     "packaging/utils.py", "canonicalize_name",
     ('sub("-", name).lower()', 'sub("-", name).upper()'),
     "Normalize names to lowercase and keep the separator rules.",
     """from packaging.utils import canonicalize_name
self.assertEqual(canonicalize_name("My.Project"), "my-project")""",
     """from packaging.utils import canonicalize_name
self.assertEqual(canonicalize_name("A__B-c"), "a-b-c")"""),
    ("tomli", "2.2.1", "cb55c73c5f4408779d0cf3eef9f762b9c9f147a77de7b258bef0a5628adc85cc",
     (), "tomli/_parser.py", "parse_literal_str",
     ("src[start_pos:pos]  # Skip ending apostrophe", "src[start_pos:stop]  # Skip ending apostrophe"),
     "Read the literal string up to the closing apostrophe without the quotes.",
     """import tomli
self.assertEqual(tomli.loads("name = 'Ada'"), {"name": "Ada"})""",
     """import tomli
self.assertEqual(tomli.loads("x = ['a', 'bc']"), {"x": ["a", "bc"]})"""),
    ("humps", "3.8.0", "060e1954d9069f428232a1adda165db0b9d8dfdce1d265d36df7fbff540acfd6",
     (), "humps/main.py", "dekebabize",
     ('return s.replace("-", "_")', 'return s.replace("-", ".")'),
     "Convert kebab-case keys to snake_case using underscores.",
     """import humps
self.assertEqual(humps.dekebabize("a-b"), "a_b")""",
     """import humps
self.assertEqual(humps.dekebabize({"a-b-c": 2}), {"a_b_c": 2})""")
]

CONTROLS = [
    "from packaging.utils import is_normalized_name\nself.assertTrue(is_normalized_name('abc'))",
    "import tomli\nself.assertEqual(tomli.loads('x = 42'), {'x': 42})",
    "import humps\nself.assertTrue(humps.is_snakecase('abc_def'))",
]


def check(case, files, broken, control, repair):
    from forgepad.wasi import run_snapshot
    import textwrap
    target = case[4]
    tests = suite(case, False) + "    def test_control(self):\n" + textwrap.indent(control, "        ") + "\n"
    hidden = suite(case, True)
    temp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    temp.mkdir()
    try:
        root = Path(temp) / "project"
        snapshot = {**files, TEST: tests}
        for name, source in snapshot.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.encode())

        def approve(folder, runs):
            return folder == root.resolve() and runs in (1, 3)

        with Client(root, state=Path(temp) / "state") as client:
            if client.detect(approve_wasi=approve) != (None, ()):
                raise RuntimeError("Unexpected baseline failure")
            snapshot[target] = broken
            (root / target).write_bytes(broken.encode())
            issue, findings = client.detect(approve_wasi=approve)
            print(case[0], len(files), "modules", findings[:3], flush=True)
            if not issue or not findings or (findings[0].path, findings[0].symbol) != case[4:6]:
                print("Miss", issue, flush=True)
                return False
            if repair:
                checks = {**files, TEST: hidden}
                if run_snapshot(checks, 60) or not run_snapshot({**checks, target: broken}, 60):
                    raise RuntimeError("Invalid hidden control")
                hit = findings[0]
                try:
                    proposal = client.debug(hit.path, case[7], profile="wasi", symbol=hit.symbol,
                                            approve_wasi=approve)
                    passed = bool(proposal) and not run_snapshot({**checks, target: proposal.after}, 60)
                    print(case[0], client.repair_method, "hidden pass", passed, flush=True)
                except (ValueError, SyntaxError) as exc:
                    print(case[0], "rejected", str(exc)[:120], flush=True)
                    passed = False
            else:
                passed = True
            actual = {p.relative_to(root).as_posix(): p.read_bytes()
                      for p in root.rglob("*") if p.is_file()}
            if actual != {k: v.encode() for k, v in snapshot.items()}:
                raise RuntimeError("Fixture changed")
            return passed
    finally:
        shutil.rmtree(temp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    inputs = [(case, *load(case, args.cache)) for case in CASES]
    sys.addaudithook(restrict)
    scores = [check(*row, control, args.repair) for row, control in zip(inputs, CONTROLS)]
    print(sum(scores), "/", len(scores))
    sys.exit(int(not all(scores)))
