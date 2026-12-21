import unittest
from unittest.mock import Mock

from forgepad.focus import guidance, targeted_retry


class MissingValues(unittest.TestCase):
    source = ("# keep\r\ndef read():\r\n    item = fetch()\r\n    value = convert(item)\r\n"
              "    return value\r\nother = 1\r\n")
    task = "If item is None, return None before conversion."

    def select(self, task, source=None):
        self.provider = Mock()
        self.provider.generate.return_value = '"A"', 5
        return targeted_retry(self.provider, "test", source or self.source, "read", task,
                              "AssertionError: failed", (), initial=True)

    def test_model_selects_guard_position(self):
        result, tokens, method = self.select(self.task + " Keep value unchanged.")
        self.assertEqual(result, self.source.replace("    value =", "    if item is None: return None\r\n    value ="))
        self.assertEqual((tokens, method), (5, "model line selection"))
        self.assertEqual(self.provider.generate.call_args.kwargs["choices"], ("A", "B"))

    def test_skip_ambiguous_instructions(self):
        for task in ["If name is None, return None", "If item is None, do not return None", "return None"]:
            self.assertIsNone(self.select(task))
            self.provider.generate.assert_not_called()

    def test_single_choice_labelled_as_rule(self):
        source = "def read():\n    item = fetch()\n    return item.upper()\n"
        result, tokens, method = self.select(self.task, source)
        self.assertEqual((tokens, method), (0, "missing result retry"))
        self.provider.generate.assert_not_called()
        self.assertIsNone(self.select(self.task, result))

    def test_tuple_hint_requires_unique_shape(self):
        code = "def read():\n    if missing: return None, None\n    return None\n"
        self.assertIn("(None, None)", guidance("unpack the pair", code))
        self.assertFalse(guidance("fix read", code))
        self.assertFalse(guidance("unpack", code + "    return None, None, None\n"))

    def test_alias_needs_matching_equality(self):
        task = "Treat jpg as an alias for jpeg"
        source = "def read(ext): return ext == 'jpeg'\n"
        self.assertIn("tuple membership", guidance(task, source))
        self.assertFalse(guidance(task, source.replace("==", "!=")))
        self.assertFalse(guidance(task, source.replace("jpeg", "png")))

    def test_guard_only_on_named_call(self):
        result, tokens, method = self.select(self.task)
        self.assertIn("if item is None:", result)
        self.assertEqual((tokens, method), (0, "missing result retry"))

    def test_tuple_shape_reused_only_for_named_handler(self):
        source = ("def read():\n    try: return load()\n    except IOError: return None\n"
                  "    except KeyError: return None, None\n")
        self.assertIsNone(self.select("Return a pair for ValueError", source))
        result, tokens, method = self.select("Return a pair for IOError", source)
        self.assertIn("except IOError: return (None, None)", result)
        self.assertEqual((tokens, method), (0, "tuple fallback retry"))

    def test_alias_selection_preserves_signature(self):
        source = ("def read(ext: str) -> int:\n    if ext == 'png': return 1\n"
                  "    if ext == 'jpeg': return 2\n    return 0\n")
        task = "Treat jpg as an alias for jpeg"
        self.assertIsNone(self.select("Do not " + task, source))
        self.provider = Mock()
        self.provider.generate.return_value = '"jpeg"', 4
        result, tokens, method = targeted_retry(self.provider, "test", source, "read",
            task, "AssertionError: failed", (), initial=True)
        self.assertEqual(self.provider.generate.call_args.kwargs["choices"], ("png", "jpeg"))
        self.assertEqual(result, source.replace("== 'jpeg'", "in ('jpeg', 'jpg')"))
        self.assertEqual((tokens, method), (4, "model line selection"))
