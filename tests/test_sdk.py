import shutil
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from forgepad import Client, Proposal
from forgepad.provider import Provider


def answer(value):
    return (chr(96)*3 + "python\n" + value + "\n" + chr(96)*3, 10)


class SDKTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
        self.tmp.mkdir()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = self.tmp/"demo"
        self.root.mkdir()
        self.path = self.root/"a.py"
        self.path.write_bytes(b"x=0\n")
        self.client = self.enterContext(Client(self.root, state=self.tmp/"state"))
        self.gen = self.enterContext(patch.object(Provider, "generate", return_value=answer("x=1")))

    def test_native_larger_retry(self):
        from unittest.mock import Mock
        small = "qwen2.5-coder:0.5b"
        self.path.write_bytes(b"def inc(x): return x\n")
        self.gen.side_effect = [answer("def inc(x): return x"), answer("def inc(x): return x+1")]
        with Client(self.root, model=small, state=self.tmp/"retry", retry_larger_local=True,
                    max_local_requests=2) as client:
            proposal = client.repair("a.py", "Increment x", Mock(side_effect=["Expected 2", None]), symbol="inc")
            self.assertEqual(proposal.tokens, 20)
            self.assertEqual([c.args[0] for c in self.gen.call_args_list], [small, "qwen2.5-coder:1.5b"])
            self.assertEqual(client.local_requests_left, 0)
            self.assertEqual(client.model, small)
            self.assertIn("1.5b", client.repair_method)
            self.assertEqual(self.path.read_bytes(), b"def inc(x): return x\n")

    def test_larger_retry_respects_cap_and_route(self):
        small = "qwen2.5-coder:0.5b"
        for kw in [dict(model=small, base="http://127.0.0.1:8000/v1"),
                   dict(model=small, approve_remote=lambda *_: True), dict(model="different")]:
            with self.assertRaises(ValueError):
                Client(self.root, retry_larger_local=True, **kw)
        self.path.write_bytes(b"def inc(x): return x\n")
        self.gen.return_value = answer("def inc(x): return x")
        with Client(self.root, model=small, state=self.tmp/"retry", retry_larger_local=True,
                    max_local_requests=1) as client:
            with self.assertRaises(PermissionError):
                client.repair("a.py", "Increment x", lambda _: "Expected 2", symbol="inc")
            self.gen.assert_called_once()

    def test_function_retry_counts_tokens_and_checks(self):
        from unittest.mock import Mock
        self.path.write_bytes(b"def inc(x): return x\n")
        for first in ("def inc(y): return y+1", "def inc(x): return x"):
            self.gen.reset_mock()
            self.gen.side_effect = [answer(first), answer("def inc(x): return x+1")]
            validate = Mock(side_effect=["Expected 2", None])
            result = self.client.repair("a.py", "Increment x", validate, symbol="inc")
            self.assertEqual(result.tokens, 20)
            self.assertEqual(self.gen.call_count, 2)
            self.assertEqual(validate.call_count, 2)
            self.assertIn("previous reply", self.gen.call_args.args[1][-1]["content"])
            self.assertEqual(self.path.read_bytes(), b"def inc(x): return x\n")

    def test_cancellation_prevents_retry(self):
        import threading
        event = threading.Event()
        self.path.write_text("def inc(x): return x")
        def respond(*args, **kwargs):
            event.set()
            return answer("def inc(x): return x")
        self.gen.side_effect = respond
        with self.assertRaises(InterruptedError):
            self.client.repair("a.py", "Increment x", lambda _: "error", symbol="inc", cancelled=event)
        self.gen.assert_called_once()

    def test_rejected_function_cannot_extend_budget(self):
        self.path.write_text("def inc(x): return x")
        self.gen.return_value = answer("def other(x): return x")
        with self.assertRaises(ValueError):
            self.client.repair("a.py", "Increment x", lambda _: "error", attempts=1, symbol="inc")
        self.gen.assert_called_once()

    def test_changed_cases_block_approved_save(self):
        cases = self.root/"forgepad.cases.json"
        cases.write_text('[["inc",[1],2]]')
        original = b"def inc(x): return x"
        self.path.write_bytes(original)
        self.gen.return_value = answer("def inc(x): return x+1")
        proposal = self.client.debug("a.py", "Increment x")
        def approve(_):
            cases.write_text('[["inc",[1],3]]')
            return True
        with self.assertRaisesRegex(ValueError, "cases changed"):
            self.client.apply(proposal, approve=approve)
        self.assertEqual(self.path.read_bytes(), original)
        with self.assertRaises(ValueError):
            self.client.apply(proposal, approve=lambda _: True)

    def test_qualified_async_method_and_refresh(self):
        self.path.write_text("class Writer:\n    def run(self): pass")
        src = self.root / "z.py"
        src.write_text("class Reader:\n    async def run(self): pass")
        self.assertEqual(self.client.locate("pkg.Reader.run()"), ("run", "z.py:2"))
        src.write_text("class Reader:\n    async def process(self): pass")
        self.assertEqual(self.client.locate("Reader.process"), ("process", "z.py:2"))
        self.gen.assert_not_called()

    def test_signature_names_only(self):
        self.path.write_text("class Other:\n    def run(self, bad): pass\n"
                             "class Reader:\n    def run(self, a: int, /, *rest, second='sample', **kw):\n"
                             "        return hidden()")
        self.gen.return_value = ('"second"', 4)
        q = "In Reader.run, what is the parameter before kw? Name only"
        self.assertEqual(self.client.ask_project(q), ("second", "a.py:4"))
        self.assertEqual(self.gen.call_args.kwargs["choices"],
                         ("self", "a", "rest", "second", "kw", "unknown"))
        content = self.gen.call_args.args[1][-1]["content"]
        for word in ("bad", "sample", "hidden", "int"):
            self.assertNotIn(word, content)
        self.gen.return_value = ('"bogus"', 4)
        with self.assertRaisesRegex(ValueError, "Invalid parameter"):
            self.client.ask_project(q)

    def test_check_adjacent_name_and_boundaries(self):
        self.path.write_text("class Example:\n    def run(self, key, *, value): pass")
        self.gen.return_value = ('"value"', 4)
        for query, expected in [("before value", "key"), ("after value", "unknown"),
                                ("before self", "unknown"), ("after missing", "unknown"),
                                ("immediately after key", "value")]:
            q = f"In Example.run, what is the parameter {query}? Identifier only"
            self.assertEqual(self.client.ask_project(q), (expected, "a.py:2"))

    def test_unknown_owner_avoids_guessing_parameter(self):
        self.path.write_text("class Other:\n    def run(self, bad): pass")
        q = "In Missing.run, what is the first parameter after self? Identifier only"
        with self.assertRaisesRegex(ValueError, "No matching clean"):
            self.client.ask_project(q)
        self.gen.assert_not_called()

    def test_locate_returns_spelling_without_model(self):
        self.path.write_text("def iterTreeEntries(): pass")
        (self.root/"test_example.py").write_text("def test_iter_tree_entries(): pass")
        self.assertEqual(self.client.locate("iterate tree entries"), ("iterTreeEntries", "a.py:1"))
        self.gen.assert_not_called()

    def test_locate_ignores_excluded_source(self):
        self.path.write_text("def private_function(): pass")
        (self.root/".forgepadignore").write_text("a.py")
        with self.assertRaises(ValueError):
            self.client.locate("private function")
        self.gen.assert_not_called()

    def test_project_question_is_scoped(self):
        self.path.write_text("noise = 5\nclass HTTPServerError:\n    pass\nother = 3\n")
        (self.root/"test_example.py").write_text("def test_http_server_error(): pass")
        self.gen.return_value = ("HTTPServerError", 4)
        self.assertEqual(self.client.ask_project("Where is HTTP server error?"),
                         ("HTTPServerError", "a.py:2"))
        prompt = self.gen.call_args.args[1][-1]["content"]
        self.assertIn("class HTTPServerError", prompt)
        for excluded in ("noise", "other =", "test_example"):
            self.assertNotIn(excluded, prompt)

    def test_project_question_declines_custom_endpoints(self):
        for url in ("https://example.org/v1", "http://127.0.0.1:1234/v1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                with Client(self.root, state=self.tmp/"state", base=url,
                            approve_remote=lambda *args: True) as client:
                    client.ask_project("lookup")
        self.gen.assert_not_called()

    def test_project_question_filters_entire_file(self):
        self.path.write_text("def lookup(): pass\npassword = " + repr("sample_value"))
        for task in ("lookup", "password="+"sample_value", " ", "a"*2001):
            with self.assertRaises(ValueError):
                self.client.ask_project(task)
        self.gen.assert_not_called()

    def test_project_question_no_match(self):
        self.path.write_text("def calculate(): pass\n")
        with self.assertRaises(ValueError):
            self.client.ask_project("missing")
        self.gen.assert_not_called()

    def test_project_question_budget(self):
        self.path.write_text("def calculate():\n    return " + repr("x"*4000))
        self.client.ask_project("calculate")
        self.assertLess(len(self.gen.call_args.args[1][-1]["content"]), 1700)

    def test_project_question_closed(self):
        self.client.close()
        with self.assertRaises(RuntimeError):
            self.client.ask_project("lookup")
        self.gen.assert_not_called()

    def test_approval_is_literal_and_single_use(self):
        p = self.client.propose("a.py", "fix")
        self.assertIn("+x=1", p.patch)
        self.assertFalse(self.client.apply(p, approve=lambda p: "no"))
        with self.assertRaises(ValueError):
            self.client.apply(p, approve=lambda p: True)
        self.assertEqual(self.path.read_bytes(), b"x=0\n")

    def test_foreign_and_stale(self):
        p = self.client.propose("a.py", "fix")
        with self.assertRaises(ValueError):
            self.client.apply(Proposal("a.py", p.before, p.after), approve=lambda p: True)
        self.path.write_bytes(b"unrelated")
        with self.assertRaises(ValueError):
            self.client.apply(p, approve=lambda p: True)
        self.assertEqual(self.path.read_bytes(), b"unrelated")

    def test_repair_in_memory_and_restore(self):
        self.gen.side_effect = [answer("x=2"), answer("x=1")]
        def check(text):
            self.assertEqual(self.path.read_bytes(), b"x=0\n")
            return None if text == "x=1\n" else "expected one"
        p = self.client.repair("a.py", "fix", check)
        self.assertEqual(p.tokens, 20)
        self.assertTrue(self.client.apply(p, approve=lambda p: True))
        self.assertEqual(self.path.read_bytes(), b"x=1\n")
        self.assertIsNone(self.client.repair("a.py", "fix", lambda text: None))
        self.client.apply(self.client.undo("a.py"), approve=lambda p: True)
        self.assertEqual(self.path.read_bytes(), b"x=0\n")

    def test_exhaustion(self):
        with self.assertRaisesRegex(ValueError, "budget"):
            self.client.repair("a.py", "fix", lambda text: "failure", attempts=1)
        self.assertEqual(self.path.read_bytes(), b"x=0\n")

    def test_restricted_inputs(self):
        for path in (".env", "../outside", "C:/outside"):
            with self.assertRaises(ValueError):
                self.client.propose(path, "read")
        with self.assertRaises(ValueError):
            self.client.ask("token=abcdefgh")
        self.gen.assert_not_called()

    def test_remote_consent_and_minimal_context(self):
        base = "https://example.invalid/v1"
        with self.assertRaises(ValueError):
            Client(self.root, base=base, state=self.tmp/"state")
        (self.root/"AGENTS.md").write_text("private")
        (self.root/"private.py").write_text("private")
        captured = []
        with Client(self.root, base=base, state=self.tmp/"state",
                    approve_remote=lambda *req: captured.append(req)) as c:
            with self.assertRaises(PermissionError):
                c.ask("Explain", path="a.py")
        self.gen.assert_not_called()
        self.assertNotIn("private", str(captured))
        self.assertIn("x=0", str(captured))

    def test_close_blocks_requests(self):
        self.client.close()
        with self.assertRaises(RuntimeError):
            self.client.ask("read")
        self.gen.assert_not_called()
