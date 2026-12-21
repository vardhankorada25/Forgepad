import unittest
from unittest.mock import Mock

from forgepad.core import Project
from forgepad.focus import diagnostic_edit, RejectedFunction


class DiagnosticTests(unittest.TestCase):
    url = "def link(x):\r\n    return quote_plus(x, safe='+/&')  # keep\r\n"
    task = "Percent-encode query separators"
    error = "AssertionError: 'a&b' != 'a%26b'"
    number = "def show(n, digits):\n    return format(n, '.%df' % (digits - 2))\n"
    trace = 'File "/app/helpers.py", line 2, in show\nValueError: Format specifier missing precision'
    precision = "Prevent negative precision"

    def test_percent_encoding(self):
        edit, method = diagnostic_edit(self.url, "link", self.task, self.error)
        self.assertEqual(edit, self.url.replace("+/&", "+/"))
        self.assertEqual(method, "URL safe characters")

    def test_ambiguous_or_unrelated(self):
        for code, task, error in [
            (self.url, "fix", self.error),
            (self.url, self.task, self.error.replace("%26", "%2B")),
            (self.url, self.task, self.error.replace("%26", "&")),
            (self.url.replace("quote_plus", "custom"), self.task, self.error),
            (self.url + self.url.splitlines(True)[1], self.task, self.error),
        ]:
            self.assertIsNone(diagnostic_edit(code, "link", task, error))

    def test_precision(self):
        edit, method = diagnostic_edit(self.number, "show", self.precision, self.trace)
        self.assertEqual(edit, self.number.replace("digits - 2", "max(0, digits - 2)"))
        self.assertEqual(method, "precision floor")

    def test_precision_requires_evidence(self):
        for code, task, error in [
            (self.number, "fix", self.trace),
            (self.number, self.precision, self.trace.replace("2", "1")),
            (self.number, self.precision, self.trace.replace("show", "other")),
            (self.number.replace("digits):", "digits, max):"), self.precision, self.trace),
            (self.number.replace("format(", "custom("), self.precision, self.trace)
        ]:
            self.assertIsNone(diagnostic_edit(code, "show", task, error))

    def test_bare_local_reply(self):
        source = "def plus(x) -> int: return x - 1\n"
        project = Mock()
        project.read.return_value = source
        def ask(answer, native=True):
            provider = Mock(native=native)
            provider.generate.return_value = answer, 11
            return Project.ask(project, provider, "tiny", "fix", "a.py", True,
                               scoped=True, symbol="plus")
        good = source.replace("x -", "x +")
        self.assertEqual(ask(good), (source, good, 11))
        for bad in (good + "run()\n", good.replace("int", "float"), "def plus("):
            with self.assertRaises(RejectedFunction):
                ask(bad)
        with self.assertRaises(ValueError):
            ask(good, False)
