import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid

from forgepad import Client
from forgepad.script_detection import pairs
from forgepad.scripts import script_validator


class ScriptDetection(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
        self.root = self.base / "src"
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.base)
        self.client = self.enterContext(Client(self.root, state=self.base / "state"))
        (self.root / "a.js").write_text("module.exports = 2")
        (self.root / "a.test.js").write_text("check(subject, 2)")

    def test_multiple_named_and_generic(self):
        names = ["sub/a.js", "sub/a.test.js", "sub/b.js", "sub/b.test.js",
                 "d/lib.rb", "d/forgepad.test.rb"]
        self.assertEqual(len(pairs(names, "scripts")), 3)
        self.assertEqual(pairs(names, "rb"), (("d/lib.rb", "d/forgepad.test.rb", "rb"),))

    def test_reject_ambiguous_missing_and_over_budget(self):
        for names in [[], ["x.test.ts"], ["a.lua", "b.lua", "forgepad.test.lua"],
                      ["a.rb", "a.test.rb", "forgepad.test.rb"],
                      [f"{i}{ext}" for i in range(17) for ext in (".js", ".test.js")]]:
            with self.assertRaises(ValueError):
                pairs(names, "scripts")

    @patch("forgepad.script_detection.run_snapshot")
    def test_approval_and_cancel(self, guest):
        for value in [False, 1, None]:
            with self.assertRaises(PermissionError):
                self.client.detect_scripts(approve_wasi=lambda *_: value)
        with self.assertRaises(InterruptedError):
            self.client.detect_scripts(approve_wasi=lambda *_: True, cancelled=Mock())
        guest.assert_not_called()

    def test_changed_during_scan(self):
        def edit(*args, **kw):
            (self.root / "a.test.js").write_text("check(subject, 3)")
            return "failed"
        with patch("forgepad.script_detection.run_snapshot", side_effect=edit):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.client.detect_scripts(approve_wasi=lambda *_: True)

    def test_named_debug_binding(self):
        check = script_validator(self.client._project, "a.js", "js")
        check.verify()
        (self.root / "forgepad.test.js").write_text("check(subject, 0)")
        self.assertRaises(ValueError, check.verify)
        self.assertRaises(ValueError, script_validator, self.client._project, "a.test.js", "js")

    @unittest.skipUnless(os.getenv("FORGEPAD_LIVE_WASI") == "1", "requires script guests")
    def test_mixed_scan(self):
        for ext, code, case in [
            ("js", "module.exports = 0;", "check(subject, 1);"),
            ("ts", "export const n: number = 0;", "check(subject.n, 1);"),
            ("lua", "return 0", "check(subject, 1)"),
            ("rb", "def value; 0; end", "check(value, 1)")]:
            (self.root / ("b." + ext)).write_text(code)
            (self.root / ("b.test." + ext)).write_text(case)
        allow = Mock(return_value=True)
        results = self.client.detect_scripts(approve_wasi=allow, timeout=100)
        allow.assert_called_once_with(self.root.resolve(), 5)
        self.assertEqual(len(results), 5)
        for result in results:
            self.assertEqual(result.checks, 1)
            if result.path == "a.js":
                self.assertIsNone(result.issue)
            else:
                self.assertIn("case 1: expected", result.issue)
