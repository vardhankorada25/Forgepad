import unittest
from unittest.mock import Mock

from forgepad.focus import Focus, RejectedFunction
from forgepad.predicates import text_boundary


class TextBoundary(unittest.TestCase):
    prefix = "Remove pre- only as a prefix"
    trim = "Trim trailing whitespace even when there is no newline"

    def edit(self, expr, task, choice, issue="AssertionError: mismatch"):
        code = "def pick(x):\r\n    return " + expr + "\r\n"
        model = Mock()
        model.generate.return_value = ('"' + choice + '"', 5)
        return text_boundary(model, "tiny", Focus(code, "pick"), task, issue)

    def test_keep_surrounding_code(self):
        result, tokens, _ = self.edit(r"'\u00e9' + x.replace('pre-', '').upper()", self.prefix, "removeprefix")
        self.assertTrue(result.endswith(r"x.removeprefix('pre-').upper()" + "\r\n"))
        self.assertEqual(tokens, 5)
        result = self.edit("x.replace('.txt', '')", "Remove .txt only as a suffix", "removesuffix")
        self.assertIn("x.removesuffix('.txt')", result[0])
        result = self.edit("x[0][3:-1].split()", self.trim, "trailing whitespace")
        self.assertIn("x[0][3:].rstrip().split()", result[0])

    def test_require_unique_matching_evidence(self):
        for expr in ("x.replace('other', '')", "x.replace('pre-', '', 1)",
                     "x.replace('pre-', '') + x.replace('pre-', '')"):
            self.assertIsNone(self.edit(expr, self.prefix, "removeprefix"))
        for expr in ("x[:-2]", "x[:-1:2]", "x[:-1] + x[:-1]"):
            self.assertIsNone(self.edit(expr, self.trim, "trailing whitespace"))
        self.assertIsNone(self.edit("x[:-1]", self.trim, "trailing whitespace", "TypeError"))
        with self.assertRaises(RejectedFunction):
            self.edit("x[:-1]", self.trim, "unknown")
