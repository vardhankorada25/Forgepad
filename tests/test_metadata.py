import unittest
from unittest.mock import Mock

from forgepad.focus import targeted_retry


class Metadata(unittest.TestCase):
    clone = ("from types import FunctionType\n"
             "def duplicate(fn):\n"
             "    out = FunctionType(fn.__code__, fn.__globals__)\n"
             "    return out\n"
             "# outside\n")
    path = "import os\ndef duplicate(p):\n    return str(p)\n"
    task = "Preserve keyword-only defaults"

    def propose(self, code, task, answer='"__kwdefaults__"', tried=()):
        self.provider = Mock()
        self.provider.generate.return_value = answer, 11
        return targeted_retry(self.provider, "local", code, "duplicate", task,
                              "AssertionError: failed", tried, initial=True)

    def test_copy(self):
        source = self.clone.replace("\n", "\r\n")
        patch, cost, method = self.propose(source, self.task)
        self.assertEqual(patch, source.replace("    return",
            "    out.__kwdefaults__ = fn.__kwdefaults__\r\n    return"))
        self.assertEqual((cost, method), (11, "model metadata selection"))
        with self.assertRaises(ValueError):
            self.propose(source, self.task, tried=(patch,))

    def test_refuse_unexpected_attribute(self):
        with self.assertRaises(ValueError):
            self.propose(self.clone, self.task, '"__globals__"')

    def test_skip_ambiguous_or_negative(self):
        for source, task in [
                (self.clone, "Do not copy defaults"),
                (self.clone.replace("    return", "    out = None\n    return"), self.task),
                (self.clone.replace("fn.__code__", "fn"), self.task),
                (self.path.replace("    return", "    os = None\n    return"), "Support path-like inputs"),
                (self.path.replace("import os", ""), "Support path-like inputs"),
                (self.path.replace("str(p)", "str(p) + str(p)"), "Support path-like inputs")]:
            self.assertIsNone(self.propose(source, task))
            self.provider.generate.assert_not_called()

    def test_path_protocol(self):
        patch, cost, _ = self.propose(self.path, "Support path-like inputs", '"os.fspath"')
        self.assertEqual(cost, 11)
        self.assertEqual(patch, self.path.replace("str(p)", "os.fspath(p)"))
