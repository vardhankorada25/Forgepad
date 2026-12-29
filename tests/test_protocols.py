import json
import unittest
from unittest.mock import Mock

from forgepad.focus import Focus, RejectedFunction, division_proposal, repair_candidate
from forgepad.predicates import protocol_edit


DIV = """def fold(op: str, a: int, b: int) -> int | None:
    if op == "+":
        return a + b
    elif op == "//":
        if b != 0:
            return a // b
    return None
"""
KEY = """def f(data):
    kind = type(data)
    return all(kind is str for item in data.keys())
"""
ROW = """def f(row, key):
    if not row.has_key(key):
        return None
    return row[key]
"""
WRAP = """def f(cb):
    spec = inspect.getfullargspec(cb)
    return spec.args
"""


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.provider = Mock(native=True)
        self.provider.generate.side_effect = lambda *a, choices: (json.dumps(choices[0]), 4)

    def test_scope(self):
        span = Focus(DIV + "keep = 1\n", "fold")
        result = division_proposal(span)
        self.assertIn("if b != 0:\n            return a / b\n", result)
        self.assertTrue(result.endswith("keep = 1\n"))
        with self.assertRaises(ValueError):
            span.merge(Focus(result, "fold").body)

    def test_guard(self):
        for src in (DIV.replace("b != 0", "a != 0"), DIV.replace('"+"', '"/"'),
                    DIV.replace("int | None", "int"), DIV.replace("a // b", "b // a"),
                    DIV.replace("    return None", DIV[DIV.index("    elif"):])):
            self.assertIsNone(division_proposal(Focus(src, "fold")))

    def test_opt_in(self):
        args = (Mock(), self.provider, "model", "fold.py", "Add true division",
                "AssertionError: missing", DIV, DIV, "fold")
        self.assertEqual(repair_candidate(*args, allow_float_return=True)[1],
                         division_proposal(Focus(DIV, "fold")))
        self.provider.generate.side_effect = None
        self.provider.generate.return_value = ('"unknown"', 5)
        with self.assertRaises(RejectedFunction):
            repair_candidate(*args, allow_float_return=True)

    def edit(self, src, task, issue="AssertionError: failed"):
        return protocol_edit(self.provider, "model", Focus("# pre\n" + src, "f"), task, issue)

    def test_renamed_variables(self):
        self.assertIn("all(type(item) is str", self.edit(KEY, "require string key type")[0])
        self.assertIn("key not in row.keys()", self.edit(
            ROW, "replace has_key with keys", "AttributeError: no has_key")[0])
        self.assertIn('getattr(cb, "__wrapped__", cb)', self.edit(WRAP, "unwrap __wrapped__")[0])

    def test_reject_ambiguity(self):
        for src in (KEY.replace("type(data)", "type(other)"),
                    KEY.replace("    return", "    kind = str\n    return"),
                    KEY.replace("return", "def nested(): return")):
            self.assertIsNone(self.edit(src, "require string key type"))
        self.assertIsNone(self.edit(WRAP, "do not unwrap __wrapped__"))
        self.assertIsNone(self.edit(ROW, "replace has_key with keys", "AttributeError: other"))
        self.provider.generate.assert_not_called()

    def test_generator_requires_inspect(self):
        src = "def f(it):\n    return it.gi_frame and it.gi_frame.f_lasti == -1\n"
        task = "Use getgeneratorstate for newly created generators. Avoid frame offsets."
        self.assertIsNone(self.edit(src, task))
        result = self.edit("import inspect\n" + src, task)
        self.assertIn("inspect.getgeneratorstate(it) == inspect.GEN_CREATED", result[0])

    def test_declined(self):
        self.provider.generate.side_effect = None
        self.provider.generate.return_value = ('"unknown"', 3)
        with self.assertRaises(RejectedFunction):
            self.edit(KEY, "require string key type")
