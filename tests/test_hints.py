import unittest
from forgepad.focus import Focus


class Hints(unittest.TestCase):
    def setUp(self):
        self.source = "def total(\n    a: int, *, b: int = 1\n) -> int:\n    return a - b\n"
        self.span = Focus(self.source, "total")

    def test_restore(self):
        for args in ["a, *, b=1", "a: int, *, b=1"]:
            reply = f"def total({args}):\n    return a + b\n"
            restored = self.span.restore_annotations(reply)
            self.assertEqual(self.span.merge(restored), self.source.replace(" - ", " + "))

    def test_reject(self):
        for head in ["def total(x, *, b=1)", "def total(a, b=1)", "def total(a, *, b=0)",
                     "def total(a: str, *, b=1)", "def total(a, *, b=1) -> str",
                     "async def total(a, *, b=1)", "@bad\ndef total(a, *, b=1)"]:
            reply = head + ":\n    return a + b\n"
            with self.assertRaises(ValueError):
                self.span.merge(self.span.restore_annotations(reply))
