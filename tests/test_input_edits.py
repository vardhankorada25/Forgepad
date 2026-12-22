import unittest
from unittest.mock import Mock

from forgepad.focus import targeted_retry


class InputEdits(unittest.TestCase):
    def choose(self, source, task, answer='"utf-8"', tried=()):
        self.provider = Mock()
        self.provider.generate.return_value = answer, 7
        return targeted_retry(self.provider, "tiny", source, "read", task,
                              "AssertionError: failed", tried, initial=True)

    def test_length_scope_and_retry(self):
        code = "# preserve\r\ndef read(x):\r\n    é = len(x)\r\n    return é\r\ny = 0\r\n"
        task = "Count UTF-8 byte length"
        patch, tokens, method = self.choose(code, task)
        self.assertEqual(patch, code.replace("len(x)", "len(x.encode('utf-8') if isinstance(x, str) else x)"))
        self.assertEqual((tokens, method), (7, "model input selection"))
        with self.assertRaises(ValueError):
            self.choose(code, task, tried=(patch,))
        self.assertNotIn("utf-8", self.provider.generate.call_args.kwargs["choices"])

    def test_no_ambiguous_or_unspecified_length(self):
        for body, task in [("len(x) + len(x)", "UTF-8 byte length"),
                           ("len(x)", "byte length"), ("len(x)", "Do not use UTF-8 byte length"),
                           ("len(x.strip())", "UTF-8 byte length")]:
            self.assertIsNone(self.choose("def read(x): return " + body, task))
            self.provider.generate.assert_not_called()

    def test_invalid_answer_never_becomes_code(self):
        with self.assertRaises(ValueError):
            self.choose("def read(x): return len(x)", "ASCII byte count", '"unexpected()"')

    def test_memoryview(self):
        source = ("def read(x):\r\n    if isinstance(x, (bytes, bytearray)):\r\n"
                  "        return x.decode()\r\n    return x\r\n")
        task = "accept memoryview"
        result, tokens, method = self.choose(source, task)
        self.assertEqual((tokens, method), (0, "input conversion retry"))
        self.provider.generate.assert_not_called()
        self.assertEqual(result, source.replace("    if ", "    if isinstance(x, memoryview):\r\n"
                                               "        x = x.tobytes()\r\n    if "))
        self.assertIsNone(self.choose(result, task))

    def test_keyword_filter(self):
        code = "def read(call): return {k.arg: k.value for k in call.keywords}\n"
        task = "skip unnamed keywords"
        result, tokens, method = self.choose(code, task)
        self.assertEqual(result, code.replace("}", " if k.arg is not None}"))
        self.assertEqual((tokens, method), (0, "unnamed keyword retry"))
        self.assertIsNone(self.choose(result, task))
        self.assertIsNone(self.choose(code.replace("keywords", "values"), task))
