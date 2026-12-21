import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid

from forgepad import Client
from forgepad.script_detection import locate, pairs
from forgepad.scripts import script_validator


class ScriptDetection(unittest.TestCase):
    def test_only_failed_calls_and_actual_lines(self):
        source = "exports.good = x => x;\n\nexports.bad = (x) => 0;"
        tests = "// note\ncheck(subject.good(1), 1);\n\ncheck(subject.bad(1), 1);"
        hit, = locate("js", source, tests, 2, "case 2: expected 1, got 0")
        self.assertEqual((hit.case, hit.test_line, hit.symbol, hit.line), (2, 4, "bad", 3))

    def test_skip_unreliable_evidence(self):
        code = "function f() {}\nmodule.exports = f;"
        check = "check(subject(), 1)"
        failure = "case 1: expected 1, got 0"
        for src, suite, count, issue in [
                (code, check, 1, None), (code, check, 2, failure),
                (code, check, 1, "case 3: expected a"),
                (code, check, 0, failure), (code + "\nfunction f() {}", check, 1, failure),
                (code, "if (x) " + check, 1, failure),
                (code, check + ";" + check, 2, failure)]:
            self.assertFalse(locate("js", src, suite, count, issue))

    def test_exported_symbols(self):
        for ext, code, call, symbol in [
                ("js", "function f() {}\nmodule.exports = f;", "subject()", "f"),
                ("js", "module.exports = function(x) {}", "subject(1)", "module.exports"),
                ("lua", "function m.add(a) end", "subject.add(1)", "add"),
                ("rb", "def multiple_of?(n)", "0.multiple_of?(0)", "multiple_of?"),
                ("ts", "export function last<T>(a:T):T;\nexport function last(a:any) {", "subject.last(1)", "last")]:
            hit, = locate(ext, code, f"check({call}, 1)", 1, "case 1: expected 1, got 0")
            self.assertEqual(hit.symbol, symbol)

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
            ("js", "exports.value = () => 0;", "check(subject.value(), 1);"),
            ("ts", "export function value(): number {return 0;}", "check(subject.value(), 1);"),
            ("lua", "local function value() return 0 end\nreturn value", "check(subject(), 1)"),
            ("rb", "def value; 0; end", "check(value(), 1)")]:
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
                self.assertFalse(result.findings)
            else:
                self.assertIn("case 1: expected", result.issue)
                hit, = result.findings
                self.assertEqual((hit.symbol, hit.line), ("value", 1))
