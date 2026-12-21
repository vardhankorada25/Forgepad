import io
import json
import shutil
import tarfile
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from forgepad import Client, Proposal
from forgepad.sandbox import case_validator, validator, functions
from forgepad.report import preview
from forgepad.container_check import snapshot, test_command


def answer(text):
    return (chr(96)*3 + "py\n" + text + "\n" + chr(96)*3, 8)


class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
        self.tmp.mkdir()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = self.tmp/"project"
        self.root.mkdir()
        self.file = self.root/"calc.py"
        self.file.write_bytes(b"def f(x): return x+1\n")
        self.raw = '[["f",[4],8],["f",[-2],-4]]'
        (self.root/"forgepad.cases.json").write_text(self.raw)
        self.c = self.enterContext(Client(self.root, state=self.tmp/"state"))

    def test_unsupported(self):
        for source in ["import os", "open('marker','w')", "while True: pass", "x=1",
                       "@unsafe\ndef f(): return 1", "def f(x=unsafe()): return 1",
                       "def f(x): return x if x else open('marker')",
                       "def f(x): return x.__class__", "def f(x): return x ** 9",
                       "def f(x): return [0]*x", "def f(x): return x<<100"]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                functions(source)

    def test_diagnostic_and_bounds(self):
        check = case_validator(self.raw)
        self.assertIn("expected 8",check(self.file.read_text()))
        self.assertIsNone(check("def f(x): return x*2 if x >= 0 else -(-x*2)"))
        self.assertIsNotNone(check("def f(x): return x//0"))
        self.assertIsNotNone(check("def f(x): return x*999999999999999999999"))
        for cases in ("[]", "{}", '[["x",[],1.2]]','[["x",["oops"],0]]'):
            with self.assertRaises(ValueError):
                case_validator(cases)

    def test_no_unsandboxed_fallback(self):
        with patch("forgepad.runner.run",side_effect=AssertionError), patch(
                "shutil.which",return_value=None), patch("forgepad.provider.Provider.generate") as gen:
            with self.assertRaises(ValueError):
                self.c.debug("calc.py","fix",profile="host")
            with self.assertRaises(PermissionError):
                self.c.debug("calc.py","fix",profile="docker")
            with self.assertRaisesRegex(ValueError,"Docker unavailable"):
                self.c.debug("calc.py","fix",profile="docker",approve_container=lambda *a: True)
            gen.assert_not_called()

    def test_preserve_interface_and_coverage(self):
        check = case_validator(self.raw, self.file.read_text())
        self.assertIsNotNone(check("def f(y): return y*2"))
        with self.assertRaises(ValueError):
            case_validator(self.raw, self.file.read_text()+"\ndef g(x): return x")
        with self.assertRaises(ValueError):
            case_validator(self.raw, "import os\n" + self.file.read_text())

    def test_rejected_then_pass(self):
        original = self.file.read_bytes()
        seen = []
        with patch("forgepad.provider.Provider.generate",side_effect=[
                answer("def f(x): return open('bad')"), answer("def f(x): return x*2")]), \
                patch("subprocess.Popen", side_effect=AssertionError):
            p = self.c.debug("calc.py","fix",on_check=seen.append)
        self.assertEqual(len(seen),3)
        self.assertIsNone(seen[-1])
        self.assertEqual(p.tokens,16)
        self.assertEqual(original,self.file.read_bytes())
        self.assertFalse(self.c.apply(p,approve=lambda p:False))
        self.assertEqual(original,self.file.read_bytes())

    def test_snapshot_overlay(self):
        buf = snapshot(self.c._project,"calc.py","replacement")
        with tarfile.open(fileobj=io.BytesIO(buf)) as archive:
            self.assertEqual(archive.extractfile("calc.py").read(),b"replacement")
        self.assertNotIn("replacement",self.file.read_text())
        with self.assertRaises(ValueError):
            snapshot(self.c._project,"absent.py","x")
        args = test_command("docker","demo")
        self.assertIn("--network=none", args)
        self.assertNotIn("--privileged",args)
        self.assertNotIn("--volume",args)
        self.assertTrue(any(x.startswith(("unix:","npipe:")) for x in args))

    def test_plan_and_review(self):
        with patch("forgepad.provider.Provider.generate",side_effect=[
                ('["Read", "Test"]',4), ('{"command":"run"}',1),
                answer("def f(x): return x*2"), ("Check negative numbers",3)]):
            self.assertEqual(self.c.plan("plan"),("Read","Test"))
            with self.assertRaises(ValueError):
                self.c.plan("plan")
            p = self.c.propose("calc.py","fix")
            self.assertIn("negative",self.c.review(p))
            self.assertIn("x+1",self.file.read_text())

    def test_preview(self):
        html = preview(Proposal("<b>", "old", "<script>alert(1)</script>"))
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("default-src 'none'",html)
        self.assertNotIn("<script>",html)
        self.assertNotIn("<b>",html)
