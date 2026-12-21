import unittest
from unittest.mock import Mock, patch

from forgepad.focus import comparisons, python_comparisons, repair_candidate
from forgepad.provider import Provider


class Selection(unittest.TestCase):
    def test_conversion_retry_requires_traceback_and_explicit_task(self):
        from forgepad.focus import conversion_retry
        code = "# header\r\ndef parse(x):\r\n    try:\r\n        return int(x)\r\n    except ValueError:  # note\r\n        return 0\r\n"
        trace = 'File "/app/code.py", line 4, in parse\nOverflowError: out of range'
        task = "Use the default on overflow"
        result = conversion_retry(code, "parse", task, trace)
        self.assertEqual(result, code.replace("ValueError", "(ValueError, OverflowError)"))
        for note, error in [("correct this", trace), (task, "OverflowError: no frame"),
                            (task, trace.replace("line 4","line 6")), (task, trace.replace("Overflow","Key"))]:
            self.assertIsNone(conversion_retry(code, "parse", note, error))
        chained = "ValueError: first\nTraceback (most recent call last):\n" + trace
        self.assertEqual(conversion_retry(code, "parse", task, chained), result)
        self.assertIsNone(conversion_retry(result, "parse", task, trace))

    def test_python_arithmetic_unicode_and_scope(self):
        from forgepad.focus import python_arithmetic
        source = 'def f(x=1+2):\r\n    """x + 1"""\r\n    return \u03c0+x  # +\r\n'
        choices = python_arithmetic(source)
        self.assertEqual(len(set(choices)), 4)
        self.assertIn(source.replace("\u03c0+x", "\u03c0*x"), choices)
        for value in choices:
            self.assertEqual(sum(a != b for a, b in zip(value, source)), 1)
        for expr in ("a**b", "x//2", "a + b * c", "lambda: a + b",
                     "f'{x+1}'", "(a +\n        b)", "'x + y'", "a | b"):
            self.assertEqual(python_arithmetic("def f(): return " + expr), [])

    def test_python_operator_prompt(self):
        provider = Mock(native=True)
        provider.generate.return_value = '"*"', 3
        project = Mock()
        src = "def calc(x):\n    # private\n    return x + 2\n\nother = 0\n"
        result = repair_candidate(project, provider, "tiny", "m.py", "fix arithmetic operator",
                                  "secret diagnostic", src, src, "calc")
        self.assertEqual(result[1], src.replace("x + 2", "x * 2"))
        self.assertEqual(result[3], "arithmetic selection")
        prompt = str(provider.generate.call_args)
        self.assertIn("return x ___ 2", prompt)
        for word in ("private", "other", "secret diagnostic"):
            self.assertNotIn(word, prompt)
        with self.assertRaises(ValueError):
            repair_candidate(project, provider, "tiny", "m.py", "fix arithmetic operator",
                             "failure", src, result[1], "calc")
        project.ask.assert_not_called()

    def test_operator_hint_retry(self):
        from forgepad.focus import operator_hint
        self.assertIsNone(operator_hint("Do not add"))
        self.assertIsNone(operator_hint("add then multiply"))
        provider = Mock(native=True)
        provider.generate.return_value = '"-"', 3
        project = Mock()
        source = "return a + b"
        args = project, provider, "tiny", "demo.js", "fix arithmetic operator for product", "failed", source
        first = repair_candidate(*args, source, "L1-1")
        second = repair_candidate(*args, first[1], "L1-1", tried=[first[1]])
        self.assertEqual(second[1:], ("return a * b", 0, "operator hint retry"))
        provider.generate.assert_called_once()

    def test_arithmetic_scope(self):
        from forgepad.focus import arithmetic
        for line in ("return a + b;\r\n", "const n = foo.length / size", "return (x & (x - 1)) === 0"):
            edits = arithmetic(line)
            self.assertEqual(len(set(edits)), 4)
            for edit in edits:
                self.assertEqual(len(edit), len(line))
                self.assertEqual(sum(a != b for a, b in zip(edit, line)), 1)
        for bad in ("return - x", "return 'a + b'", "x + y // a", "a / b + c",
                    "x + y\nz", "x++", "x => x + y", "return /a + b/", "x + -y"):
            self.assertEqual(arithmetic(bad), [])

    def test_no_arithmetic_fallback(self):
        provider = Mock(native=True)
        project = Mock()
        source = "return x + y + z"
        with self.assertRaisesRegex(ValueError, "simple line"):
            repair_candidate(project, provider, "tiny", "demo.js", "fix arithmetic operator",
                             "failed", source, source, "L1-1")
        provider.generate.assert_not_called()
        project.ask.assert_not_called()

    def test_arithmetic_retry(self):
        initial = "private\n  return a + b;\r\ntail"
        project = Mock()
        project.read.return_value = initial
        provider = Mock(native=True)
        provider.generate.side_effect = lambda *args, choices: ('"' + choices[0] + '"', 5)
        args = project, provider, "tiny", "a.ts", "Fix arithmetic operator", "fail", initial
        tried = []
        for count in range(4, 0, -1):
            result = repair_candidate(*args, initial, "L2-2", tried=tried)
            self.assertEqual(result[3], "arithmetic selection")
            self.assertNotIn(result[1], tried)
            tried.append(result[1])
            self.assertEqual(len(provider.generate.call_args.kwargs["choices"]), count)
            self.assertNotIn("private", str(provider.generate.call_args))
        with self.assertRaisesRegex(ValueError, "exhausted"):
            repair_candidate(*args, initial, "L2-2", tried=tried)
        project.ask.assert_not_called()

    def test_quotes_and_comments(self):
        line = "  return s === ' > ' && x >= 0;\r\n"
        self.assertEqual(len(comparisons(line)), 3)
        for edited in comparisons(line):
            self.assertIn("' > '", edited)
            self.assertTrue(edited.endswith(";\r\n"))
        for bad in ("a > b // comment","x >= y\nz > 2", "f(' > ')", "x => x < 2"):
            self.assertEqual(comparisons(bad), [])

    def test_direction_candidates(self):
        self.assertEqual(comparisons("x < a ? a : x < b ? b : x"),
                         ["x > a ? a : x < b ? b : x", "x < a ? a : x > b ? b : x"])

    def test_python_tokens(self):
        body = 'def f(x):\r\n    return x>0  # >\r\n'
        self.assertIn(body.replace("x>0", "x>=0"), python_comparisons(body))
        self.assertEqual(python_comparisons("def f(x): return 0 < x < 2"), [])
        self.assertEqual(python_comparisons("def f(x): return x < 0 or x > 10"), [])

    def choose(self, reply, previous=None):
        self.provider = Mock(native=True)
        self.provider.generate.return_value = reply, 7
        initial = "header\nreturn a > b;\ntail"
        project = Mock()
        project.read.return_value = initial
        return repair_candidate(project, self.provider, "tiny", "file.js", "fix", "bad",
                                initial, previous or initial, "L2-2")

    def test_selection_and_retry(self):
        before, after, tokens, method = self.choose('"A"')
        self.assertEqual(after, before.replace(">", "<"))
        self.assertEqual((tokens, method), (7, "model selection"))
        self.assertNotIn("header", str(self.provider.generate.call_args))
        self.assertNotEqual(after, self.choose('"A"', after)[1])

    def test_python_menu_preserves_long_body(self):
        source = "def f(n):\n    if n > 2:\n        return n\n" + "    # other work\n"*180 + "    return 0\n"
        provider = Mock(native=True)
        provider.generate.return_value = '"A"', 4
        project = Mock()
        project.read.return_value = source
        result = repair_candidate(project, provider, "tiny", "demo.py", "fix comparison",
                                  "wrong output", source, source, "f")
        self.assertEqual(result[1], source.replace("n > 2", "n < 2"))
        prompt = provider.generate.call_args.args[1][-1]["content"]
        self.assertLess(len(prompt), 500)
        self.assertIn("A: if n < 2:", prompt)

    def test_failed_comparisons_never_repeat(self):
        source = "def f(n): return n > 1"
        provider = Mock(native=True)
        provider.generate.return_value = '"A"', 4
        project = Mock()
        project.read.return_value = source
        tried = []
        def select():
            return repair_candidate(project, provider, "tiny", "demo.py", "fix comparison",
                                    "wrong", source, tried[-1] if tried else source, "f", tried=tried)[1]
        for _ in range(3):
            tried.append(select())
        self.assertEqual(len(set(tried)), 3)
        with self.assertRaisesRegex(ValueError, "exhausted"):
            select()
        self.assertEqual(provider.generate.call_count, 3)

    def test_invalid_selection(self):
        for reply in ('"D"', 'null', '{}', '["A"]', 'return true;', '"A" extra'):
            with self.assertRaises(ValueError):
                self.choose(reply)

    def test_remote_route_does_not_select(self):
        project = Mock()
        project.ask.return_value = "a < b", "a > b", 1
        provider = Mock(native=False)
        result = repair_candidate(project, provider, "test", "a.ts", "fix", "bad",
                                  "a < b", "a < b", "L1-1")
        self.assertEqual(result[3], "model")
        provider.generate.assert_not_called()

    def test_local_schema_and_metrics(self):
        provider = Provider()
        response = {"message": {"content": '"A"'}, "eval_count": 4,
                    "eval_duration": 900, "load_duration": -1}
        with patch.object(provider, "models", return_value=["demo"]), patch.object(
                provider, "request", return_value=response) as request:
            self.assertEqual(provider.generate("demo", [], choices=("A","B")), ('"A"', 4))
            payload = request.call_args.args[1]
            self.assertEqual(payload["format"], {"type":"string","enum":["A","B"]})
            self.assertEqual(payload["options"]["num_predict"], 16)
            self.assertEqual(provider.performance, {"eval_duration":900, "eval_count":4})

    def test_price_validation(self):
        p = Provider()
        self.assertIsNone(p.estimate_usd(1, 2))
        p.usage = [500000, 250000]
        self.assertEqual(p.estimate_usd(1, 4), 1.5)
        for invalid in (True, "1", -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                p.estimate_usd(invalid, 0)
