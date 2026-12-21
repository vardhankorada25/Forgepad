"""Benchmark contract tests. No model, runtime or network required."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import historical_check
import holdout_check
from offline_test import restrict


class HoldoutTests(unittest.TestCase):
    def test_guard_allows_only_local_model(self):
        restrict("socket.getaddrinfo", ("127.0.0.1", 11434))
        for endpoint in (("127.0.0.1", 80), ("example.invalid", 443), ("192.0.2.1", 11434)):
            with self.assertRaises(PermissionError):
                restrict("socket.getaddrinfo", endpoint)
            with self.assertRaises(PermissionError):
                restrict("socket.connect", (None, endpoint))
            with self.assertRaises(PermissionError):
                restrict("socket.sendto", (None, endpoint))

    def test_duplicate_mutations_are_rejected(self):
        case = holdout_check.CASES[0]
        for text in ("no match", case[4][0] * 2):
            with patch.object(holdout_check, "extract", return_value=text):
                with self.assertRaisesRegex(ValueError, "exactly one"):
                    holdout_check.prepare(case, None)

    def test_hidden_test_is_only_in_scoring_guest(self):
        case = holdout_check.CASES[0]
        checks = []

        def guest(files, timeout):
            body = files["tests/test_issue.py"]
            code = files["subject.py"]
            checks.append((code, body))
            return "failed" if code == "broken" or code == "overfit" and "123" in body else None

        def debug(target, task, **opts):
            root = client.call_args.args[0]
            self.assertEqual(Path(root, target).read_text(), "broken")
            self.assertNotIn("123", Path(root, "tests/test_issue.py").read_text())
            self.assertNotIn("123", task)
            self.assertEqual(opts["profile"], "wasi")
            self.assertEqual(opts["attempts"], 2)
            opts["on_check"]("failed")
            opts["on_check"](None)
            return SimpleNamespace(after="overfit")

        with patch.object(historical_check, "Client") as client, patch.object(
            historical_check, "run_snapshot", side_effect=guest
        ), patch("builtins.print"):
            instance = client.return_value.__enter__.return_value
            instance.debug.side_effect = debug
            self.assertFalse(historical_check.run(case, "broken", "correct", "fake"))
            instance.apply.assert_not_called()
        self.assertEqual(checks[-1][0], "overfit")
        self.assertIn("123", checks[-1][1])

    def test_missing_negative_control_stops_before_inference(self):
        with patch.object(historical_check, "run_snapshot", return_value=None), patch.object(
            historical_check, "Client"
        ) as client:
            with self.assertRaisesRegex(RuntimeError, "invalid release controls"):
                historical_check.run(holdout_check.CASES[0], "broken", "correct", "fake")
            client.assert_not_called()

class RetryTests(unittest.TestCase):
    def test_repeated_import_is_narrow(self):
        from forgepad.focus import Focus
        body = "def size(x):\n    return sys.getsizeof(x)\n"
        for header in ("import sys\n", "sys = fake\n"):
            focus = Focus(header + body, "size")
            self.assertEqual(focus.without_repeated_import("import sys\n" + body), body)
            for extra in ("import sys as other", "import other", "from sys import path",
                          "import sys, os", "import sys\nstart()", "import sys\n@wrap"):
                reply = extra + "\n" + body
                with self.assertRaises(ValueError):
                    focus.merge(focus.without_repeated_import(reply))
        reply = "import sys\n" + body
        self.assertEqual(Focus(body, "size").without_repeated_import(reply), reply)

    def test_membership(self):
        from forgepad.focus import membership_retry
        line = "    if x in a and x in b: return 0\n"
        code = "def skip(x,a,b):\n" + line
        self.assertEqual(membership_retry(code, "skip", "AssertionError: mismatch"),
                         code.replace(" and ", " or "))
        for invalid in (code + line, code.replace("x in b", "y in b"),
                        code.replace("in b", "in a"), code.replace("in b", "in b()")):
            self.assertIsNone(membership_retry(invalid, "skip", "AssertionError: wrong"))
        self.assertIsNone(membership_retry(code, "skip", "timeout"))

    def test_bit_selection(self):
        from unittest.mock import Mock
        from forgepad.focus import choose_bit_edit
        provider = Mock()
        code = "def pack(x):\n    return x << 8\n"
        def choose(src, output):
            provider.generate.return_value = output, 7
            return choose_bit_edit(provider, "tiny", src, "pack", "16 bit field",
                                   "AssertionError: mismatch")
        self.assertEqual(choose(code, '"16"'), (code.replace("8","16"), 7, "model bit selection"))
        self.assertNotIn("8", provider.generate.call_args.kwargs["choices"])
        flags = code.replace("<< 8", "& 8")
        self.assertEqual(choose(flags, '"|"')[0], flags.replace("&", "|"))
        with self.assertRaises(ValueError):
            choose(code, '"8"')
        with self.assertRaises(ValueError):
            choose(code, '"unlisted"')
        provider.reset_mock()
        for other in ("x << y", "x << 3", "x & y | z", "x << 8 << 16"):
            self.assertIsNone(choose(code.replace("x << 8", other), '"16"'))
        provider.generate.assert_not_called()

    def test_explicit_width_and_structural_noop(self):
        from unittest.mock import Mock
        from forgepad.focus import choose_bit_edit, repair_candidate, RejectedFunction
        src = "def pack(x): return x << 8"
        provider = Mock(native=True)
        project = Mock()
        project.ask.return_value = src, src.replace("x << 8", "(x << 8)"), 9
        with self.assertRaises(RejectedFunction):
            repair_candidate(project, provider, "small", "a.py", "shift by 16 bits",
                             "AssertionError: bad", src, src, "pack")
        result = choose_bit_edit(provider, "small", src, "pack", "shift by 16 bits",
                                 "AssertionError: bad")
        self.assertEqual(result, (src.replace("8", "16"), 0, "explicit bit width retry"))
        provider.generate.assert_not_called()
