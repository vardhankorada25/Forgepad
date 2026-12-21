import unittest

from forgepad.focus import diagnostic_edit


class TestLoopBounds(unittest.TestCase):
    code = """def build():
    for i in range(3): print(i)
    for j in range(1, 4): print(j)
"""
    task = "Use zero-based loop sizes 2 and 6."
    issue = "AssertionError: 6 != 8"

    def test_two_counts_with_matching_delta(self):
        result, method = diagnostic_edit(self.code, "build", self.task, self.issue)
        self.assertEqual(method, "explicit loop bounds")
        self.assertEqual(result, self.code.replace("(3)", "(2)").replace("(1, 4)", "(6)"))

    def test_skip_incompatible_changes(self):
        for code, task, issue in [
                (self.code, self.task, "AssertionError: 6 != 7"),
                (self.code, "fix it", self.issue),
                (self.code.replace("1, 4", "1, 4, 2"), self.task, self.issue),
                (self.code.replace("3", "n"), self.task, self.issue),
                (self.code, self.task * 2, self.issue),
                (self.code, self.task.replace("6", "80"), "AssertionError: 6 != 82")]:
            self.assertIsNone(diagnostic_edit(code, "build", task, issue))
