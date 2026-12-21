"""Bounded retry and package benchmark contracts."""
import unittest
from unittest.mock import Mock, patch

import multi_check
from forgepad.focus import targeted_retry, repair_candidate


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.provider = Mock(native=True)
        self.issue = "AssertionError: mismatch"

    def choose(self, source, task, tried=()):
        return targeted_retry(self.provider, "local", source, "format_value", task, self.issue, tried)

    def test_padding_preserves_scope_and_nonascii(self):
        source = ("# unchanged\r\ndef format_value(n):\r\n"
                  "    return '«' + '*' * (n - 1) + '>>'\r\nother = 1\r\n")
        replacement = source.replace("n - 1", "n - 3")
        self.assertEqual(self.choose(source, "Fix width"), (replacement, 0, "padding retry"))
        self.assertIsNone(self.choose(source, "Fix width", [replacement]))
        self.assertIsNone(self.choose(replacement, "Fix width"))
        self.assertIsNone(self.choose(source.replace("'*'", "'**'"), "Fix width"))
        self.provider.generate.assert_not_called()

    def test_delimiter_retry_after_failed_proposal(self):
        source = "def format_value(x): return ',' in x\n"
        project = Mock()
        project.read.return_value = source
        actual = repair_candidate(project, self.provider, "local", "demo.py", "Preserve fractions",
                                  self.issue, source, source.replace("in x", "in x.strip()"),
                                  "format_value")
        self.assertEqual(actual, (source, source.replace("in x", "not in x"), 0, "delimiter retry"))
        self.assertIsNone(self.choose(source, "Display text"))
        self.assertIsNone(self.choose(source.replace("','", "'word'"), "decimal"))
        self.assertIsNone(self.choose(source.replace("x\n", "x.strip()\n"), "decimal"))
        self.provider.generate.assert_not_called()

    def test_invalid_choice_never_becomes_source(self):
        source = "def format_value(x): return x.upper()\n"
        for answer in ('"Z"', '["A"]', 'print(1)'):
            self.provider.generate.return_value = answer, 1
            with self.assertRaises(ValueError):
                self.choose(source, "Capitalize")
        self.provider.generate.return_value = '"A"', 3
        result = self.choose(source, "Capitalize")
        self.assertEqual(result, (source.replace("upper", "capitalize"), 3, "model line selection"))
        self.assertEqual(self.provider.generate.call_args.kwargs["choices"], ("A","B","C"))

    def test_retry_requires_assertion_and_local_scope(self):
        source = "def format_value(x): return x.upper()\n"
        self.issue = "Timeout"
        self.assertIsNone(self.choose(source, "Capitalize"))
        for native, refs in [(False, ()), (True, ("ref.py",))]:
            self.provider.native = native
            project = Mock()
            project.ask.return_value = source, source.replace("upper","lower"), 4
            repair_candidate(project, self.provider, "local", "a.py", "Capitalize",
                             "AssertionError: wrong", source, source, "format_value", refs, retry=True)
        self.provider.generate.assert_not_called()


    def test_window_edit_uses_only_one_bounded_argument(self):
        source = "def format_value(xs): return windowed(xs, 3, fill=None)\n"
        self.provider.generate.return_value = '"B"', 2
        selected = self.choose(source, "Fix window size")
        self.assertEqual(selected, (source.replace("3", "2"), 2, "model line selection"))
        self.assertIsNone(self.choose(source.replace("3", "n"), "Return adjacent pairs"))
        self.assertIsNone(self.choose(source.replace("windowed","unrelated"), "Return adjacent pairs"))
        self.assertIsNone(self.choose(source, "Sort alphabetically"))

    def test_explicit_group_size_needs_no_model(self):
        source = "def format_value(xs): return windowed(xs, 3, fill=None)\n"
        pairs = source.replace("3", "2")
        self.assertEqual(self.choose(source, "Return adjacent pairs"), (pairs, 0, "window retry"))
        self.assertEqual(self.choose(pairs, "Return adjacent triples"), (source, 0, "window retry"))
        self.assertIsNone(self.choose(pairs, "Return adjacent pairs"))
        self.assertIsNone(self.choose(source, "Return adjacent pairs", [pairs]))
        self.provider.generate.assert_not_called()

    def test_single_location_choice_is_distinguished_from_model(self):
        source = "def format_value(a,b): return a.upper(), b.upper()\n"
        task = "Capitalize the first letter of the second string"
        self.provider.generate.return_value = '"B"', 2
        chosen = self.choose(source, task)
        self.assertEqual(chosen[0], source.replace("b.upper", "b.capitalize"))
        self.assertEqual(self.choose(source, task, [chosen[0]]),
                         (source.replace("a.upper", "a.capitalize"), 0, "case retry"))
        self.provider.generate.assert_called_once()

    def test_range_choice_rejects_original_even_with_spacing(self):
        source = "def format_value(n): return range(n+1)\n"
        self.provider.generate.return_value = '"A"', 2
        self.assertEqual(self.choose(source, "Produce windows")[0], source.replace("n+1", "n"))
        self.assertEqual(self.provider.generate.call_args.kwargs["choices"], ("A","B"))
        self.assertIsNone(self.choose(source.replace("n+1", "n+2"), "Produce windows"))


class PackageTests(unittest.TestCase):
    def test_hidden_suites_are_separate(self):
        for case in multi_check.CASES:
            visible = multi_check.suite(case, False)
            hidden = multi_check.suite(case, True)
            self.assertNotIn(case[9].splitlines()[-1], visible)
            self.assertNotIn("TestTimeparse", visible)
            self.assertNotEqual(visible, hidden)

    def test_invalid_control_fails_closed(self):
        case = multi_check.CASES[0]
        for failure, active in [(None, 1), ("ImportError", 1), ("AssertionError: wrong", 0)]:
            def check(files, timeout, report):
                mutated = files[case[4]] == "broken"
                report(active if mutated else 1, 0)
                return failure if mutated else None
            with patch.object(multi_check, "run_snapshot", side_effect=check), self.assertRaises(RuntimeError):
                multi_check.controls(case, {case[4]: "original"}, "broken")
