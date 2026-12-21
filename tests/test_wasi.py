import os
from pathlib import Path
import tempfile
import shutil
import threading
import unittest
from unittest.mock import patch
import uuid
from forgepad import Client
from forgepad.wasi import collect, run_snapshot, wasi_validator, unpack


class WasiPolicy(unittest.TestCase):
    def setUp(self):
        temp = Path(tempfile.gettempdir())/uuid.uuid4().hex
        temp.mkdir()
        self.addCleanup(shutil.rmtree, temp)
        self.root = temp/'source'
        (self.root/'tests').mkdir(parents=True)
        self.testfile = self.root/'tests/test_main.py'
        self.testfile.write_text('import unittest')
        (self.root/'target.py').write_text('x=1')
        self.client = self.enterContext(Client(self.root, state=temp/'state'))
        self.project = self.client._project

    def test_decline_no_host(self):
        with patch('forgepad.wasi.run_snapshot',side_effect=AssertionError), patch('forgepad.runner.run',side_effect=AssertionError):
            for consent in [None,lambda *_:False,lambda *_:1]:
                with self.assertRaises(PermissionError):
                    self.client.debug('target.py','fix',profile='wasi',approve_wasi=consent)
            self.assertRaises(ValueError,wasi_validator,self.project,'tests/test_main.py')

    def test_snapshot_guard_during_review(self):
        check = wasi_validator(self.project, "target.py")
        check.verify()
        (self.root/"dependency.py").write_text("x=2")
        with self.assertRaisesRegex(ValueError, "changed"):
            check.verify()

    def test_platform_wheels(self):
        from forgepad.wasi import engine_package, ENGINES
        self.assertEqual(len({pin for _, pin in ENGINES.values()}), 5)
        for host, (url, digest) in ENGINES.items():
            with patch("forgepad.wasi.engine_key", return_value=host):
                self.assertEqual(engine_package(), (url, digest))
                self.assertRegex(digest, r"^[a-f0-9]{64}$")
                self.assertTrue(url.startswith("https://files.pythonhosted.org/"))
        with patch("forgepad.wasi.engine_key", return_value="unknown"):
            with self.assertRaisesRegex(RuntimeError, "Unsupported"):
                engine_package()

    def test_integrity(self):
        with patch.dict(os.environ,FORGEPAD_WASI=str(self.root)):
            with self.assertRaisesRegex(ValueError,'Missing'):
                unpack(self.root/'unpacked')
            (self.root/'rt.whl').write_bytes(b'not the pinned package')
            with self.assertRaisesRegex(ValueError,'integrity'):
                unpack(self.root/'unpacked')
            self.assertFalse((self.root/'unpacked').exists())

    def test_snapshot_changed(self):
        check = wasi_validator(self.project,'target.py')
        self.testfile.write_text('# test removed')
        with patch('forgepad.wasi.run_snapshot',return_value=None):
            with self.assertRaisesRegex(ValueError,'changed'):
                check('x=2')

    def test_filter(self):
        (self.root/'.env').write_text('secret')
        (self.root/'private.txt').write_text('private')
        (self.root/'.forgepadignore').write_text('private.txt')
        self.assertEqual(set(collect(self.project)),{'target.py','tests/test_main.py'})
        (self.root/'config.py').write_text('password = "somethinglong"')
        self.assertRaises(ValueError,collect,self.project)

    def test_cancel(self):
        flag = threading.Event()
        flag.set()
        with self.assertRaises(InterruptedError):
            wasi_validator(self.project,'target.py',cancelled=flag)('x=3')


@unittest.skipUnless(os.getenv('FORGEPAD_LIVE_WASI')=='1','opt-in live Windows WASI checks')
class LiveWasi(unittest.TestCase):
    def run_case(self, body, timeout=30, event=None):
        text='import unittest\nclass T(unittest.TestCase):\n def test_case(self):\n  '+body.replace('\n','\n  ')
        return run_snapshot({'tests/test_case.py':text,'subject.py':'x=5'},timeout,event)

    def test_boundaries(self):
        with patch.dict(os.environ,FORGEPAD_CANARY='outside'):
            self.assertIsNone(self.run_case("""import os,sys,subject
self.assertEqual(subject.x,5)
self.assertEqual(sys.platform,'wasi')
self.assertNotIn('FORGEPAD_CANARY',os.environ)
for name in ['/app/subject.py','/app/new','/lib/new']:
    with self.assertRaises(OSError): open(name,'w')
for name in ['/app/../runtime/python.wasm','/runtime/python.wasm','/Windows/win.ini']:
    with self.assertRaises(OSError): open(name,'r')
with self.assertRaises((ImportError,OSError,AttributeError,NotImplementedError)):
    import socket
    socket.socket().connect(('127.0.0.1',1))
with self.assertRaises((ImportError,OSError,AttributeError,NotImplementedError)):
    import subprocess
    subprocess.run(['echo','forbidden'])
print('X'*50000)"""))

    def test_diagnostics(self):
        self.assertIn("AssertionError",self.run_case("self.assertEqual(1,2)"))
        with self.assertRaisesRegex(RuntimeError,"No active"):
            self.run_case("self.skipTest('skip')")
        with self.assertRaisesRegex(RuntimeError,"No active"):
            run_snapshot({'tests/test_empty.py':'pass'},30)
        with self.assertRaisesRegex(RuntimeError,"did not complete"):
            self.run_case("import os; os._exit(0)")

    def test_limits(self):
        with self.assertRaises(TimeoutError):
            self.run_case("while True: pass",1)
        with self.assertRaisesRegex(RuntimeError,'trapped'):
            self.run_case("while True: pass")
        self.assertIsNone(self.run_case("with self.assertRaises(MemoryError): bytearray(200000000)"))
        stop=threading.Event()
        timer=threading.Timer(1,stop.set)
        timer.start()
        try:
            with self.assertRaises(InterruptedError):
                self.run_case("while True: pass",event=stop)
        finally:
            timer.cancel()
