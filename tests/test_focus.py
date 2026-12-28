import unittest
from unittest.mock import patch
from forgepad.focus import Focus
from forgepad.core import Project
from forgepad.wasi import wasi_validator


class FocusTests(unittest.TestCase):
    def test_overload_scope(self):
        stub = "@t.overload\ndef run(x: int) -> int: ...\n"
        body = "def run(x): return x\n"
        fixed = body.replace("return x", "return abs(x)")
        self.assertEqual(Focus(stub + body, "run").merge(fixed), stub + fixed)
        for bad in (stub, stub + "@wrap\n" + body, body + stub, body + body,
                    stub.replace("...", "return 0") + body, stub.replace("t.", "other.") + body):
            with self.assertRaises(ValueError):
                Focus(bad, "run")

    def test_scope(self):
        old = "# leave unchanged\r\n"*500+"def fix(x): return x\r\n\r\nTAIL=2\r\n"
        from unittest.mock import Mock
        p = Mock()
        p.read.return_value=old
        provider = Mock()
        provider.generate.return_value=(chr(96)*3+"py\ndef fix(x): return x*2\n"+chr(96)*3,20)
        before,after,n=Project.ask(p,provider,"test","fix","large.py",True,scoped=True,symbol="fix")
        self.assertEqual(old,before)
        self.assertEqual(after,old.replace('return x','return x*2'))
        self.assertNotIn("leave unchanged",str(provider.generate.call_args))
        self.assertNotIn("TAIL",str(provider.generate.call_args))

    def test_scope_guard(self):
        focus=Focus("def fix(x): return x","fix")
        for bad in ("def fix(y): return y", "def other(x): pass", "def fix(x): pass\nopen('x')",
                    "@decorator\ndef fix(x): pass", "async def fix(x): pass"):
            self.assertRaises(ValueError,focus.merge,bad)
        self.assertRaises(ValueError,Focus,"def fix(): pass\ndef fix(): pass","fix")
        self.assertRaises(ValueError,Focus,"def fix(): pass","missing")

    def test_reduced_suite(self):
        reports=iter([(5,0),(5,1)])
        def simulate(files,timeout,cancel,report):
            report(*next(reports))
        with patch("forgepad.wasi.collect",return_value={'a.py':'x=1'}), patch(
                'forgepad.wasi.run_snapshot',side_effect=simulate):
            check=wasi_validator(None,'a.py')
            check('x=1')
            self.assertIn('5 active',check.summary)
            with self.assertRaisesRegex(RuntimeError,'Fewer'):
                check('x=2')
