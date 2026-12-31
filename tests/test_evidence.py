import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from forgepad import Client
from forgepad.evidence import failing_method


TEST = "tests/test_math.py"
SOURCE = """class Check:
    def test_add(self):
        self.assertEqual(add(3, 4), 7)

    def test_other(self):
        unrelated = 999
"""
ERROR = '  File "/app/tests/test_math.py", line 3, in test_add\nAssertionError: -1 != 7'
OLD = "def add(a, b):\n    return a - b\n"
NEW = OLD.replace(" - ", " + ")


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "repo"
        (root / "tests").mkdir(parents=True)
        (root / TEST).write_text(SOURCE)
        (root / "calc.py").write_bytes(OLD.encode())
        self.root = root
        self.client = Client(root, state=root.parent / "state")
        self.addCleanup(self.client.close)

    def repair(self, check, **kwargs):
        return self.client.repair("calc.py", "Correct addition", check, symbol="add",
                                  test_context=TEST, **kwargs)

    def test_success_without_test_prompt(self):
        with patch.object(self.client._route, "generate", return_value=(NEW, 6)) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertEqual(result.after, NEW)
            self.assertEqual(call.call_count, 1)
            self.assertNotIn("self.assertEqual", str(call.call_args))

    def test_failed_proposal_retry(self):
        wrong = OLD.replace(" - ", " * ")
        with patch.object(self.client._route, "generate", side_effect=[(wrong, 4), (NEW, 7)]) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertEqual(result.tokens, 11)
            self.assertEqual(result.after, NEW)
            prompt = call.call_args.args[1][-1]["content"]
            self.assertIn("return a * b", prompt)
            self.assertIn("self.assertEqual", prompt)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_rejection_feedback(self):
        from forgepad.evidence import retry_hint
        self.assertNotIn("private", retry_hint("private"))
        self.assertIn("syntax", retry_hint("Malformed function"))
        with patch.object(self.client._route, "generate", side_effect=[(OLD, 2), (NEW, 4)]) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertIn("executable expression", call.call_args.args[1][-1]["content"])
            self.assertEqual(result.tokens, 6)

    def test_local_retry_preserves_omitted_types(self):
        typed = OLD.replace("a, b):", "a: int, b: int) -> int:")
        fixed = typed.replace(" - ", " + ")
        path = self.root / "calc.py"
        path.write_bytes(typed.encode())
        with patch.object(self.client._route, "generate", side_effect=[(typed, 5), (NEW, 6)]):
            result = self.repair(lambda text: None if text == fixed else ERROR)
            self.assertEqual(result.after, fixed)
            self.assertEqual(result.tokens, 11)
            self.assertEqual(path.read_bytes(), typed.encode())

    def test_approved_third_attempt(self):
        with patch.object(self.client._route, "generate",
                          side_effect=[(OLD, 2), (OLD, 3), (NEW, 5)]) as call:
            seen = []
            result = self.repair(lambda text: seen.append(text) or (None if text == NEW else ERROR),
                                 attempts=3)
            self.assertEqual(seen, [OLD, NEW])
            self.assertEqual(result.tokens, 10)
            self.assertNotEqual(call.call_args_list[1], call.call_args_list[2])
            last = call.call_args_list[2].args[1][-1]["content"]
            self.assertIn("Correct addition", last)
            self.assertIn("def add", last)
            self.assertNotIn("self.assertEqual", last)
            self.assertNotIn("AssertionError", last)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_rejected_replies_respect_budget(self):
        with patch.object(self.client._route, "generate", return_value=(OLD, 3)) as call:
            with self.assertRaises(ValueError):
                self.repair(lambda text: ERROR, attempts=3)
            self.assertEqual(call.call_count, 3)

    def test_local_retry(self):
        with patch.object(self.client._route, "generate", side_effect=[(OLD, 5), (NEW, 6)]) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertEqual(result.after, NEW)
            self.assertEqual(result.tokens, 11)
            prompt = call.call_args.args[1][-1]["content"]
            self.assertIn("self.assertEqual", prompt)
            self.assertNotIn("unrelated", prompt)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_ambiguous_or_wrong_path(self):
        for issue in [ERROR.replace("math", "other"), ERROR.replace("3,", "6,"),
                      ERROR.replace("test_add", "test_other"),
                      ERROR + "\n" + ERROR.replace("3,", "2,")]:
            self.assertIsNone(failing_method(TEST, SOURCE, issue))
        self.assertIsNone(failing_method(TEST, SOURCE.replace("add(3", "x" * 1700 + "(3"), ERROR))

    def test_invalid_source(self):
        self.assertIsNone(failing_method(TEST, "def test_add(:", ERROR))

    def test_changed_context(self):
        def check(source):
            (self.root / TEST).write_text("changed")
            return ERROR
        with self.assertRaisesRegex(ValueError, "context changed"):
            self.repair(check)

    def test_reject_external_route(self):
        with patch.object(self.client, "_route") as provider:
            provider.native = False
            with self.assertRaises(ValueError):
                self.repair(lambda text: ERROR)
            provider.generate.assert_not_called()

    def test_scope_and_budget(self):
        with patch.object(self.client._route, "generate", return_value=(NEW + "x = 4\n", 1)) as call:
            with self.assertRaises(ValueError):
                self.repair(lambda text: ERROR, attempts=1)
            self.assertEqual(call.call_count, 1)
