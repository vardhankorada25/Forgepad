import unittest
from unittest.mock import Mock

from forgepad.focus import targeted_retry, RejectedFunction


class CaseEdit(unittest.TestCase):
    def propose(self, expr, answer='"lowercase"', task="Ignore case", issue="AssertionError: failed"):
        provider = Mock()
        provider.generate.return_value = answer, 5
        code = "def run(s):\r\n    return s, " + expr + "\r\n"
        return targeted_retry(provider, "tiny", code, "run", task, issue, (), initial=True)

    def test_only_operand_changes(self):
        for expr in ["s == 'x'", "'hi' in s", "s.endswith(('.txt', '.py'))",
                     "s in {'red', 'blue'}", "'?' and s != 'ok'"]:
            patch, tokens, _ = self.propose(expr)
            self.assertEqual(patch, "def run(s):\r\n    return s, " +
                             expr.replace("s", "s.lower()", 1) + "\r\n")
            self.assertEqual(tokens, 5)

    def test_skip_ambiguous_or_missing_evidence(self):
        for expr in ["s == 'X'", "s == 'a' or s == 'b'", "s.startswith('a', 1)",
                     "s == b'x'", "s in ('a', 1)", "s == other"]:
            self.assertIsNone(self.propose(expr))
        self.assertIsNone(self.propose("s == 'x'", task="Never ignore case"))
        self.assertIsNone(self.propose("s == 'x'", issue="ValueError: failed"))
        with self.assertRaises(RejectedFunction):
            self.propose("s == 'x'", answer='"exact"')
