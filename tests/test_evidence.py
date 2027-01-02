import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from forgepad import Client
from forgepad.evidence import failing_method


TEST = "tests/test_math.py"
SOURCE = """class Check:
    def test_add(self):
        self.assertEqual(add(3, 4), 7)

    def test_other(self):
        unrelated = 999
"""
ERROR = '  File "/app/tests/test_math.py", line 3, in test_add\nAssertionError: -1 != 7'
OLD = "def add(a, b):\n    return a - b\n"
NEW = OLD.replace(" - ", " + ")


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "repo"
        (root / "tests").mkdir(parents=True)
        (root / TEST).write_text(SOURCE)
        (root / "calc.py").write_bytes(OLD.encode())
        self.root = root
        self.client = Client(root, state=root.parent / "state")
        self.addCleanup(self.client.close)

    def repair(self, check, **kwargs):
        return self.client.repair("calc.py", "Correct addition", check, symbol="add",
                                  test_context=TEST, **kwargs)

    def test_completion_retry(self):
        with Client(self.root, state=self.root.parent / "other", completion_retry=True) as c:
            with patch.object(c._route, "generate", side_effect=[
                    ("return a - b", 2), (OLD, 3), ("a + b", 5)]) as generate:
                result = c.repair("calc.py", "Correct addition", lambda t: None if t == NEW else ERROR,
                                  symbol="add", test_context=TEST, attempts=3)
                self.assertEqual(result.tokens, 10)
                self.assertEqual(c.repair_method, "local return completion")
                self.assertTrue(generate.call_args_list[0].args[1][-1]["content"].endswith(
                    "def add(a, b):\n    "))

    def test_completion_scope(self):
        from forgepad.evidence import complete_function
        from forgepad.focus import RejectedFunction
        def propose(reply):
            with patch.object(self.client._route, "generate", return_value=(reply, 4)):
                return complete_function(self.client._project, self.client._route, "model",
                                         "calc.py", "add", OLD, "Correct addition")
        self.assertEqual(propose("return a + b\n" + chr(96)*3)[1], NEW)
        for text in ("return a + b\nx=1", "def add(a,b): return 1", "break", ""):
            with self.assertRaises(RejectedFunction):
                propose(text)

    def test_completion_incompatible(self):
        for options in (dict(base="https://example.org"), dict(expression_first=True), dict(body_only=True)):
            with self.assertRaises(ValueError):
                Client(self.root, completion_retry=True, **options)

    def test_compact_preserves_original_contract(self):
        from forgepad.focus import Focus
        import ast
        span = Focus("def read(x: int = 2) -> int:\r\n    'prior docs'\r\n    return x\r\n", "read")
        self.assertEqual(span.compact(), "def read(x=2):\n    return x")
        reply = span.restore_compact("def read(x=2):\n    'changed'\n    return x+1")
        self.assertIn("\r\n", reply)
        self.assertEqual(ast.get_docstring(ast.parse(span.merge(reply)).body[0]), "prior docs")

    def test_compact_rejects_scope_changes(self):
        from forgepad.focus import Focus
        span = Focus("def read(x: int = 2) -> int:\n    return x\n", "read")
        for reply in ("def read(y=2): return y", "def read(x=3): return x",
                      "def read(x: str=2): return x", "def read(x=2): return x\na=1",
                      "@dec\ndef read(x=2): return x"):
            with self.assertRaises(ValueError):
                span.restore_compact(reply)

    def test_success_without_test_prompt(self):
        with patch.object(self.client._route, "generate", return_value=(NEW, 6)) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertEqual(result.after, NEW)
            self.assertEqual(call.call_count, 1)
            self.assertNotIn("self.assertEqual", str(call.call_args))

    def test_failed_proposal_retry(self):
        wrong = OLD.replace(" - ", " * ")
        with patch.object(self.client._route, "generate", side_effect=[(wrong, 4), (NEW, 7)]) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertEqual(result.tokens, 11)
            self.assertEqual(result.after, NEW)
            prompt = call.call_args.args[1][-1]["content"]
            self.assertIn("return a * b", prompt)
            self.assertIn("self.assertEqual", prompt)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_rejection_feedback(self):
        from forgepad.evidence import retry_hint
        self.assertNotIn("private", retry_hint("private"))
        self.assertIn("syntax", retry_hint("Malformed function"))
        with patch.object(self.client._route, "generate", side_effect=[(OLD, 2), (NEW, 4)]) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertIn("executable expression", call.call_args.args[1][-1]["content"])
            self.assertEqual(result.tokens, 6)

    def test_local_retry_preserves_omitted_types(self):
        typed = OLD.replace("a, b):", "a: int, b: int) -> int:")
        fixed = typed.replace(" - ", " + ")
        path = self.root / "calc.py"
        path.write_bytes(typed.encode())
        with patch.object(self.client._route, "generate", side_effect=[(typed, 5), (NEW, 6)]):
            result = self.repair(lambda text: None if text == fixed else ERROR)
            self.assertEqual(result.after, fixed)
            self.assertEqual(result.tokens, 11)
            self.assertEqual(path.read_bytes(), typed.encode())

    def test_approved_fourth_attempt(self):
        with patch.object(self.client._route, "generate",
                          side_effect=[(OLD, 2), (OLD, 3), (OLD, 1), ('{"line":2,"action":"replace","code":"return a + b"}', 5)]) as call:
            seen = []
            result = self.repair(lambda text: seen.append(text) or (None if text == NEW else ERROR),
                                 attempts=4)
            self.assertEqual(seen, [OLD, NEW])
            self.assertEqual(result.tokens, 11)
            self.assertNotEqual(call.call_args_list[1], call.call_args_list[3])
            last = call.call_args_list[3].args[1][-1]["content"]
            self.assertIn("Correct addition", last)
            self.assertIn("def add", last)
            self.assertNotIn("self.assertEqual", last)
            self.assertEqual(call.call_args_list[3].kwargs["edit_lines"], [2])
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_vocabulary_restrictions(self):
        for kw in (dict(body_only=True), dict(rebuild_from_test=True),
                   dict(base="http://localhost:1234"), dict(approve_remote=lambda *a: True)):
            with self.assertRaises(ValueError):
                Client(self.root, vocabulary_retry=True, **kw)

    def test_avoid_rechecking_failed_logic(self):
        self.client = Client(self.root, state=self.root.parent / "state2", vocabulary_retry=True)
        self.addCleanup(self.client.close)
        wrong = OLD.replace(" - ", " * ")
        repeat = "def add(a, b):\n    'new docs'\n    pass\n    return (a*b)\n"
        with patch.object(self.client._route, "generate",
                          side_effect=[(wrong, 2), (repeat, 3), (NEW, 5)]) as call:
            seen = []
            result = self.repair(lambda text: seen.append(text) or (None if text == NEW else ERROR),
                                 attempts=3)
            self.assertEqual(seen, [OLD, wrong, NEW])
            self.assertEqual(result.tokens, 10)
            self.assertEqual(self.client.repair_method, "local vocabulary rebuild")
            last = call.call_args.args[1][-1]["content"]
            self.assertNotIn("return a", last)
            self.assertNotIn("self.assertEqual", last)

    def test_demonstration_restrictions(self):
        for kwargs in [dict(demonstration_retry=1),
                       dict(demonstration_retry=True, vocabulary_retry=True),
                       dict(demonstration_retry=True, base="https://example.invalid")]:
            with self.assertRaises(ValueError):
                Client(self.root, **kwargs)

    def test_return_completion(self):
        self.client = Client(self.root, state=self.root.parent / "expr", expression_first=True)
        self.addCleanup(self.client.close)
        with patch.object(self.client._route, "generate", return_value=("a+b\n" + chr(96)*3, 8)) as g:
            proposal = self.repair(lambda s: None if s == NEW else ERROR)
            self.assertEqual((proposal.after, proposal.tokens), (NEW, 8))
            self.assertEqual(g.call_args.args[1][-1]["content"].splitlines()[-1], "    return ")
            self.assertEqual(self.client.repair_method, "local return completion")
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_expression_scope(self):
        from forgepad.evidence import complete_return
        from forgepad.focus import RejectedFunction
        from unittest.mock import Mock
        route = Mock(native=True)
        original = "def f(x):\r\n    return (\r\n        '\u00e9')  # keep\r\nz = 9\r\n"
        def request(reply):
            route.generate.return_value = reply, 7
            return complete_return(Mock(), route, "model", "m.py", "f", original, "change")
        self.assertEqual(request("x")[1], "def f(x):\r\n    return x  # keep\r\nz = 9\r\n")
        for text in ("x; pass", "x\nz=1", "(yield x)", "(x:=3)", "await x", ""):
            with self.assertRaises(RejectedFunction):
                request(text)
        for options in (dict(base="https://example.invalid"), dict(body_only=True)):
            with self.assertRaises(ValueError):
                Client(self.root, expression_first=True, **options)

    def test_default_no_demonstrations(self):
        with patch.object(self.client._route, "generate",
                          side_effect=[(OLD, 2), (OLD, 3), (NEW, 5)]) as call:
            self.repair(lambda text: None if text == NEW else ERROR, attempts=3)
            self.assertEqual(len(call.call_args_list[2].args[1]), 2)

    def test_approved_third_attempt(self):
        self.client = Client(self.root, state=self.root.parent / "state3", demonstration_retry=True)
        self.addCleanup(self.client.close)
        with patch.object(self.client._route, "generate",
                          side_effect=[(OLD, 2), (OLD, 3), (NEW, 5)]) as call:
            seen = []
            result = self.repair(lambda text: seen.append(text) or (None if text == NEW else ERROR),
                                 attempts=3)
            self.assertEqual(seen, [OLD, NEW])
            self.assertEqual(result.tokens, 10)
            self.assertNotEqual(call.call_args_list[1], call.call_args_list[2])
            turns = call.call_args_list[2].args[1]
            self.assertEqual([m["role"] for m in turns],
                             ["system", "user", "assistant", "user", "assistant", "user"])
            self.assertNotIn("Correct addition", str(turns[:-1]))
            self.assertEqual(len(call.call_args_list[1].args[1]), 2)
            last = turns[-1]["content"]
            self.assertIn("Correct addition", last)
            self.assertIn("def add", last)
            self.assertNotIn("self.assertEqual", last)
            self.assertNotIn("AssertionError", last)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_rejected_replies_respect_budget(self):
        with patch.object(self.client._route, "generate", return_value=(OLD, 3)) as call:
            with self.assertRaises(ValueError):
                self.repair(lambda text: ERROR, attempts=3)
            self.assertEqual(call.call_count, 3)

    def test_local_retry(self):
        with patch.object(self.client._route, "generate", side_effect=[(OLD, 5), (NEW, 6)]) as call:
            result = self.repair(lambda text: None if text == NEW else ERROR)
            self.assertEqual(result.after, NEW)
            self.assertEqual(result.tokens, 11)
            prompt = call.call_args.args[1][-1]["content"]
            self.assertIn("self.assertEqual", prompt)
            self.assertNotIn("unrelated", prompt)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_ambiguous_or_wrong_path(self):
        for issue in [ERROR.replace("math", "other"), ERROR.replace("3,", "6,"),
                      ERROR.replace("test_add", "test_other"),
                      ERROR + "\n" + ERROR.replace("3,", "2,")]:
            self.assertIsNone(failing_method(TEST, SOURCE, issue))
        self.assertIsNone(failing_method(TEST, SOURCE.replace("add(3", "x" * 1700 + "(3"), ERROR))

    def test_invalid_source(self):
        self.assertIsNone(failing_method(TEST, "def test_add(:", ERROR))

    def test_changed_context(self):
        def check(source):
            (self.root / TEST).write_text("changed")
            return ERROR
        with self.assertRaisesRegex(ValueError, "context changed"):
            self.repair(check)

    def test_reject_external_route(self):
        with patch.object(self.client, "_route") as provider:
            provider.native = False
            with self.assertRaises(ValueError):
                self.repair(lambda text: ERROR)
            provider.generate.assert_not_called()

    def test_scope_and_budget(self):
        with patch.object(self.client._route, "generate", return_value=(NEW + "x = 4\n", 1)) as call:
            with self.assertRaises(ValueError):
                self.repair(lambda text: ERROR, attempts=1)
            self.assertEqual(call.call_count, 1)

    def test_structured_edit_bounds(self):
        import json
        from forgepad.evidence import anchors, local_edit
        from forgepad.focus import Focus, RejectedFunction
        source = 'def f(x):\r\n    "doc"\r\n    return x\r\n\r\nother = 1\r\n'
        span = Focus(source, "f")
        self.assertEqual(anchors(span), [3])
        def run(line, action, code):
            with patch.object(self.client._route, "generate", return_value=(
                    json.dumps(dict(line=line, action=action, code=code)), 8)):
                return local_edit(self.client._project, self.client._route, "test", "calc.py",
                                  "fix", "failure", span, anchors(span), [])
        self.assertEqual(run(3, "before", "if x is None:\n    return 0")[1],
                         source.replace("    return x", "    if x is None:\r\n        return 0\r\n    return x"))
        for line, action, code in [(1,"before","pass"), (2,"replace","pass"),
                                   (3,"replace","return x"), (3,"after","bad("),
                                   (3,"before","pass\rglobal x"), (3,"replace","pass\n"*9),
                                   (4,"after","pass"), (3,"delete","pass")]:
            with self.subTest(line=line, action=action, code=code), self.assertRaises(RejectedFunction):
                run(line, action, code)

    def test_native_edit_request(self):
        route = self.client._route
        response = {"message": {"content": "{}"}, "prompt_eval_count": 10, "eval_count": 5}
        with patch.object(route, "models", return_value=["local"]), patch.object(
                route, "request", return_value=response) as request:
            self.assertEqual(route.generate("local", [], edit_lines=[3, 7]), ("{}", 15))
            path, payload = request.call_args.args
            self.assertEqual(path, "/chat")
            schema = payload["format"]
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(set(schema["required"]), {"line", "action", "code"})
            self.assertEqual(schema["properties"]["line"]["enum"], [3, 7])
            self.assertEqual(set(schema["properties"]["action"]["enum"]), {"before", "after", "replace"})
            route.generate("local", [])
            self.assertNotIn("format", request.call_args.args[1])

    def test_rebuild_from_contract(self):
        with Client(self.root, state=self.root.parent / "alt", rebuild_from_test=True) as client:
            with patch.object(client._route, "generate", side_effect=[(OLD, 3), (NEW, 5)]) as call:
                result = client.repair("calc.py", "Correct addition", lambda text: None if text == NEW else ERROR,
                                       symbol="add", test_context=TEST, attempts=2)
            self.assertEqual(result.after, NEW)
            self.assertEqual(result.tokens, 8)
            self.assertEqual(client.repair_method, "local contract rebuild")
            prompt = call.call_args.args[1][-1]["content"]
            self.assertNotIn("a - b", prompt)
            self.assertIn("def add(a, b)", prompt)
            self.assertIn("self.assertEqual", prompt)
            self.assertNotIn("unrelated", prompt)
            self.assertEqual((self.root / "calc.py").read_text(), OLD)

    def test_rebuild_scope_and_repetition(self):
        from forgepad.evidence import rebuild
        from forgepad.focus import RejectedFunction
        for answer in [OLD, NEW + "extra = 42", NEW.replace("add(", "sub("),
                       NEW.replace("return a + b", "pass"), "def add("]:
            with self.subTest(answer=answer), patch.object(self.client._route, "generate",
                    return_value=(answer, 2)), self.assertRaises(RejectedFunction):
                rebuild(self.client._project, self.client._route, "test", "calc.py",
                        "add", OLD, "fix", "example", [])

    def test_rebuild_preserves_docstring(self):
        from forgepad.evidence import rebuild
        source = OLD.replace("    return", '    """Contract."""\n    return')
        with patch.object(self.client._route, "generate", return_value=(NEW, 3)):
            result = rebuild(self.client._project, self.client._route, "test", "calc.py",
                             "add", source, "fix", "example", [])
        self.assertEqual(result[1], source.replace(" - ", " + "))

    def test_rebuild_rejects_external_provider(self):
        with self.assertRaisesRegex(ValueError, "native local"):
            Client(self.root, base="https://example.org", rebuild_from_test=True)


class BodyRepairs(unittest.TestCase):
    setUp = Evidence.setUp

    def run_body(self, answers, old=OLD):
        (self.root / "calc.py").write_bytes(old.encode())
        with Client(self.root, state=self.root.parent / "body", body_only=True) as client:
            with patch.object(client._route, "generate", side_effect=answers) as call:
                result = client.repair("calc.py", "Correct addition",
                    lambda text: None if "return a + b" in text else ERROR,
                    symbol="add", test_context=TEST, attempts=len(answers))
                self.assertTrue(call.call_args.kwargs["body_only"])
                self.assertEqual((self.root / "calc.py").read_bytes(), old.encode())
                return result

    def test_retains_interface_and_scope(self):
        old = "x = 1\r\ndef add(a: int, b=2) -> int:\r\n    \"\"\"Sum\"\"\"\r\n    return a - b\r\ny = 2\r\n"
        result = self.run_body([('{"body":"return a + b"}', 9)], old)
        self.assertEqual(result.after, old.replace("a - b", "a + b"))

    def test_bad_responses_do_not_escape(self):
        from forgepad.focus import RejectedFunction
        for raw in ['{}', '[]', 'not json', '{"body":1}', '{"body":"return a + b","extra":1}',
                    '{"body":"pass","body":"return a + b"}', '{"body":"return ("}',
                    '{"body":"def add(x): return a + b"}', '{"body":"return a - b"}',
                    '{"body":"def add(a,b): return a + b\\nx = 4"}']:
            with self.subTest(raw=raw), self.assertRaises(RejectedFunction):
                self.run_body([(raw, 3)])

    def test_truncated_response_retried(self):
        self.run_body([ValueError("Output truncated. Request a smaller edit."),
                       ('{"body":"return a + b"}', 5)])

    def test_retry_budget_and_usage(self):
        result = self.run_body([("bad", 2), ('{"body":"return a + b"}', 5)])
        self.assertEqual(result.tokens, 7)

    def test_local_only(self):
        for kwargs in [dict(base="https://example.org"), dict(rebuild_from_test=True)]:
            with self.assertRaises(ValueError):
                Client(self.root, body_only=True, **kwargs)

    def test_echoed_evidence(self):
        import json
        example = failing_method(TEST, SOURCE, ERROR)
        for echo in [example, "self.assertEqual(add(3, 4), 7)"]:
            ans = json.dumps({"body": NEW + "\n# tests\n" + echo})
            self.assertEqual(self.run_body([(ans, 5)]).after, NEW)

    def test_no_partial_or_modified_echo(self):
        from forgepad.evidence import without_test_echo
        example = failing_method(TEST, SOURCE, ERROR)
        for extra in [example.replace("7", "8"), example + "\nx = 10", "assert True"]:
            self.assertEqual(without_test_echo(NEW + extra, example), NEW + extra)

    def test_standard_retry_discards_exact_test_only(self):
        example = failing_method(TEST, SOURCE, ERROR)
        with patch.object(self.client._route, "generate",
                          side_effect=[(OLD, 3), (NEW + "\n" + example, 6)]):
            result = self.client.repair("calc.py", "Correct addition",
                lambda text: None if text == NEW else ERROR, symbol="add",
                test_context=TEST, attempts=2)
            self.assertEqual(result.after, NEW)
