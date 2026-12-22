import unittest
from unittest.mock import Mock

from forgepad.focus import targeted_retry


class Predicates(unittest.TestCase):
    guards = ("def run(x, y, fallback):\r\n"
              "    if not x: x = fallback\r\n"
              "    if not y: y = fallback\r\n"
              "    return x, y\r\n")
    quotes = """def run(s):
    return s[0] in ("'", '"')
"""
    predicate = "def run(x):\n    if x:\n        return True\n"

    def edit(self, code, task, answer='"None"', tried=(), issue="AssertionError: wrong"):
        self.provider = Mock()
        self.provider.generate.return_value = answer, 6
        return targeted_retry(self.provider, "tiny", code, "run", task, issue, tried, initial=True)

    def test_default_group(self):
        task = "Use default for missing inputs"
        patch, cost, _ = self.edit(self.guards, task)
        self.assertEqual(patch, self.guards.replace("not x", "x is None").replace("not y", "y is None"))
        self.assertEqual(cost, 6)
        self.assertIsNone(self.edit(self.guards, task, tried=(patch,)))
        self.provider.generate.assert_not_called()

    def test_invalid_reply(self):
        with self.assertRaises(ValueError):
            self.edit(self.guards, "Keep zero when applying defaults", '"custom()"')

    def test_no_ambiguous_edits(self):
        for source, task in [
                (self.guards.replace("y = fallback", "y = 1"), "Keep zero with defaults"),
                (self.guards, "Never change zero default"),
                (self.predicate.replace("return True", "return 1"), "boolean result"),
                (self.predicate + "    return None\n", "boolean result"),
                (self.predicate.replace("return True", "yield True"), "boolean result"),
                (self.quotes, "Strip double quotes"),
                (self.quotes.replace("s[0]", "s"), "Accept backticks")]:
            self.assertIsNone(self.edit(source, task))
            self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(self.predicate, "boolean result", issue="TypeError: bad"))

    def test_fallthrough_and_suffix(self):
        code = self.predicate + "# next\n"
        patch, cost, _ = self.edit(code, "Return a boolean")
        self.assertEqual(patch, self.predicate + "    return False\n# next\n")
        self.assertEqual(cost, 0)

    def test_quote_membership(self):
        patch, cost, _ = self.edit(self.quotes, "Support backticks")
        self.assertIn(repr(chr(96)), patch)
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()
