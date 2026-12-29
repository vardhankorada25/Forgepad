import unittest
from unittest.mock import Mock

from forgepad.focus import targeted_retry, RejectedFunction


class CaseEdit(unittest.TestCase):
    def propose(self, expr, answer='"yes"', task="Ignore case", issue="AssertionError: failed"):
        provider = Mock()
        provider.generate.return_value = answer, 5
        code = "def run(s):\r\n    return s, " + expr + "\r\n"
        return targeted_retry(provider, "tiny", code, "run", task, issue, (), initial=True)

    def test_only_operand_changes(self):
        for expr in ["s == 'x'", "'hi' in s", "s.endswith(('.txt', '.py'))",
                     "s in {'red', 'blue'}", "'\u00e9' and s != 'ok'"]:
            patch, tokens, _ = self.propose(expr)
            self.assertEqual(patch, "def run(s):\r\n    return s, " +
                             expr.replace("s", "s.lower()", 1) + "\r\n")
            self.assertEqual(tokens, 5)

    def test_skip_ambiguous_or_missing_evidence(self):
        for expr in ["s == 'Xy'", "s == 'a' or s == 'b'", "s.startswith('a', 1)",
                     "s == b'x'", "s in ('a', 1)", "s == other"]:
            self.assertIsNone(self.propose(expr))
        self.assertIsNone(self.propose("s == 'x'", task="Never ignore case"))
        self.assertIsNone(self.propose("s == 'x'", issue="ValueError: failed"))
        with self.assertRaises(RejectedFunction):
            self.propose("s == 'x'", answer='"no"')

    def test_uppercase_and_mixed_set(self):
        self.assertIn("s.upper() != 'ABC'", self.propose("s != 'ABC'")[0])
        self.assertIsNone(self.propose("s in ('abc', 'DEF')"))


class MissingInput(unittest.TestCase):
    def guard(self, source, task, issue, answer):
        provider = Mock()
        provider.generate.return_value = answer, 4
        return targeted_retry(provider, "tiny", source, "run", task, issue, (), initial=True)

    def test_guard_last_element_after_slice(self):
        code = "def run(x):\n    a = x[:2]\n    a[-1] = a[-1][:1]\n    return ''.join(a)\n"
        task = "Return an empty string for an empty slice"
        issue = "a[-1] = a[-1][:1]\nIndexError: list index out of range"
        patch = self.guard(code, task, issue, '"string"')[0]
        self.assertIn("    if not a:\n        return ''\n    a[-1]", patch)
        for candidate in (code.replace("x[:2]", "x"), code.replace("a[-1]", "a[2]"),
                          code.replace("a = x", "a = []\n    a = x")):
            self.assertIsNone(self.guard(candidate, task, issue, '"string"'))

    def test_none_preserves_docstring_and_falsey_inputs(self):
        source = "def run(v):\n    'doc'\n    raise ValueError(v)\n"
        task = "Return False for None"
        issue = "ValueError: invalid value None"
        patch = self.guard(source, task, issue, '"False"')[0]
        self.assertIn("'doc'\n    if v is None:\n        return False\n    raise", patch)
        self.assertIsNone(self.guard(source, task, "ValueError: bad", '"False"'))
        self.assertIsNone(self.guard(source.replace("(v):", "(v, b):"), task, issue, '"False"'))
        with self.assertRaises(RejectedFunction):
            self.guard(source, task, issue, '"unknown"')
