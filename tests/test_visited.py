import unittest
from unittest.mock import Mock

from forgepad.focus import Focus, RejectedFunction
from forgepad.predicates import visited_guard, sequence_edit


class Visited(unittest.TestCase):
    source = """def items(values):
    seen = set()
    for x in values:
        yield x
        seen.add(x)
"""
    task = "Skip already seen records before yielding them"

    def edit(self, code, choice="continue", task=task):
        model = Mock()
        model.generate.return_value = ('"' + choice + '"', 3)
        return visited_guard(model, "tiny", Focus(code, "items"), task, "AssertionError: extra")

    def test_guard(self):
        result, tokens, _ = self.edit(self.source.replace("\n", "\r\n"))
        self.assertIn("if x in seen:\r\n            continue\r\n        yield x", result)
        self.assertEqual(tokens, 3)
        with self.assertRaises(RejectedFunction):
            self.edit(self.source, "break")

    def test_decline(self):
        self.assertIsNone(self.edit(self.source, task="Do not skip already seen values when yielding"))
        for old, new in [("set()", "[]"), ("add(x)", "add(y)"),
                         ("yield x", "yield x\n        yield x"),
                         ("yield x", "if x in seen: continue\n        yield x"),
                         ("yield x", "seen = set()\n        yield x")]:
            self.assertIsNone(self.edit(self.source.replace(old, new)))


class Sequences(unittest.TestCase):
    scalar = "Convert integer size to a one-element list"
    fallback = "Return None for an empty slice"
    code = "def build(size):\n    return send(dims=size)\n"
    loop = """def select(xs):
    out = []
    for x in xs:
        if x:
            out.append(slice(x))
        else:
            out.append(slice(0, 0))
    return out
"""

    def edit(self, code, task, choice):
        model = Mock()
        model.generate.return_value = ('"' + choice + '"', 4)
        name = "build" if "def build" in code else "select"
        return sequence_edit(model, "tiny", Focus(code, name), task, "AssertionError: mismatch")

    def test_edits(self):
        self.assertIn("if isinstance(size, int):\n        size = [size]",
                      self.edit(self.code, self.scalar, "list")[0])
        self.assertIn("else:\n            return None\n", self.edit(self.loop, self.fallback, "None")[0])

    def test_declines(self):
        with self.assertRaises(RejectedFunction):
            self.edit(self.code, self.scalar, "tuple")
        self.assertIsNone(self.edit(self.code, "Never " + self.scalar, "list"))
        self.assertIsNone(self.edit(self.code.replace("dims=size", "dims=other"), self.scalar, "list"))
        self.assertIsNone(self.edit(self.loop.replace("0, 0", "0, 1"), self.fallback, "None"))
        self.assertIsNone(self.edit(self.loop.replace("0, 0))", "0, 0))  # keep"), self.fallback, "None"))
