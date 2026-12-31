import os
import shutil
import tempfile
import uuid
import unittest
from pathlib import Path
from unittest.mock import patch
from forgepad import Client
from forgepad.focus import script_retry, Lines, literal_retry, guidance
from forgepad.scripts import script_validator, bundle
from forgepad.wasi import run_snapshot
from forgepad.languages import scan


class ScriptTests(unittest.TestCase):
    def setUp(self):
        base=Path(tempfile.gettempdir())/uuid.uuid4().hex
        self.root=base/'src'
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree,base)
        self.c=self.enterContext(Client(self.root,state=base/'state'))
        (self.root/'time.js').write_text("module.exports = 2;")
        (self.root/'forgepad.test.js').write_text("check(subject,3)")

    def test_guard_retries(self):
        from forgepad.focus import guard_retry
        original = "def f(n):\r\n    return n\r\n"
        result, method = guard_retry(original,None,"negative n must return False")
        self.assertEqual(method,"guard retry")
        self.assertEqual(result,"def f(n):\r\n    if n < 0:\r\n        return False\r\n    return n\r\n")
        self.assertEqual(guard_retry(original,None,"change it"),(None,None))
        self.assertEqual(script_retry("return a.at(0);","L1-1","use index -1")[0],"return a.at(-1);")
        self.assertEqual(script_retry("return 'a.at(0)';","L1-1","use index -1"),(None,None))

    def test_malformed_scoped_reply(self):
        from forgepad.focus import repair_candidate
        from unittest.mock import Mock
        source = "def f(n):\n    return n\n"
        p = Mock()
        p.ask.side_effect = SyntaxError("bad output")
        p.read.return_value = source
        result = repair_candidate(p,None,"test","f.py","negative n must return False",
                                  "failure",source,source,"f")
        self.assertEqual(result[3],"guard retry")
        self.assertIn("if n < 0:",result[1])
        with self.assertRaises(SyntaxError):
            repair_candidate(p,None,"test","f.py","change it","failure",source,source,"f")

    def test_ts_integrity(self):
        (self.root/"ts.js").write_text("invalid")
        with patch.dict(os.environ, FORGEPAD_WASI=str(self.root)):
            with self.assertRaisesRegex(ValueError,"integrity"):
                bundle("ts","export const a=1","check(subject.a,1)")

    @unittest.skipUnless(os.getenv("FORGEPAD_LIVE_WASI")=="1","live WASI")
    def test_new_guest_limits(self):
        for profile,code,tests in [
            ("ts","export const value:string=typeof process","check(subject.value,'undefined');check(typeof require,'undefined')"),
            ("rb","class Sample; end", 'check(ENV["PATH"],nil)\ncheck(File.exist?("/etc/passwd"),false)\ncheck((File.write("/app/x","x") rescue :blocked),:blocked)')]:
            self.assertIsNone(run_snapshot(bundle(profile,code,tests),60,script=profile))
            self.assertTrue(run_snapshot(bundle(profile,code,"check(1,2)"),60,script=profile))

    def test_summary(self):
        p=self.c._project
        for i in range(25):
            p.log("user","task "+str(i))
        self.assertIn("task 24",p.summary())
        self.assertNotIn("task 0",p.summary())
        self.assertIn("user 25",p.summary())
        self.assertEqual(len(p.history(100)),25)
        p.save("recent.py", None, "x = 1")
        self.assertIn("recent.py", self.c.summary())
        self.assertNotIn("x = 1", self.c.summary())

    def test_profiles(self):
        for profile in ('js','lua','ts','rb'):
            with self.assertRaises(PermissionError):
                self.c.debug('time.js','fix',profile=profile)
        with self.assertRaises(ValueError):
            script_validator(self.c._project,'forgepad.test.js','js')
        with self.assertRaises(ValueError):
            script_validator(self.c._project,'time.js','lua')
        with self.assertRaises(ValueError):
            bundle('js','token=abcdefghi','check(subject,3)')

    def test_scoping(self):
        scope=Lines('a\r\nb\r\nc','L2-2')
        self.assertEqual(scope.merge('d\n'),'a\r\nd\r\nc')
        for span in ('L0-1','L1-4','L2-1','L-1','bad'):
            self.assertRaises(ValueError,Lines,'a\nb',span)
        self.assertIsNone(literal_retry('x=2+3','L1-1','Use 4'))
        self.assertIsNone(literal_retry('x=2','L1-1','change it'))
        self.assertEqual(literal_retry('x=2','L1-1','Use 4'),'x=4')
        self.assertIn('if size < 0',guidance('negative size should return False','def f(size): return True'))
        self.assertEqual('',guidance('negative size should return False','def f(a,b): return True'))

    def test_comparison_retry(self):
        self.assertEqual(script_retry("return a < b;", "L1-1", "repair")[0],"return a >= b;")
        self.assertEqual(script_retry("return a < b;\nreturn a > b;", "L1-2", "repair"),(None,None))
        self.assertEqual(script_retry("return 'a < b';", "L1-1", "repair"),(None,None))

    def test_unchanged_retry(self):
        answer=chr(96)*3+'js\nmodule.exports = 2;\n'+chr(96)*3
        with patch('forgepad.provider.Provider.generate',return_value=(answer,5)), patch(
                'forgepad.scripts.run_snapshot',side_effect=['wrong',None]):
            p=self.c.debug('time.js','Use 3',profile='js',symbol='L1-1',approve_wasi=lambda *_:True)
            self.assertEqual(p.after,'module.exports = 3;')
            self.assertEqual(self.c.repair_method,'literal retry')
            self.assertEqual((self.root/'time.js').read_text(),p.before)

    def test_changed_tests(self):
        check=script_validator(self.c._project,'time.js','js')
        (self.root/'forgepad.test.js').write_text('check(1,1)')
        with patch('forgepad.scripts.run_snapshot',return_value=None):
            self.assertRaises(ValueError,check,'module.exports=3')

    def test_discovery(self):
        for suffix,code in [('js','export function Locate() {}'),('ts','interface Locate {}'),
                            ('lua','local function Locate() end'),('rs','pub fn Locate() {}'),
                            ('java','public class Locate {}'),('cs','public class Locate {}'),
                            ('go','func Locate() {}'),('rb','def Locate')]:
            self.assertIn('Locate',scan('a.'+suffix,code)[0])
            (self.root/('a.'+suffix)).write_text(code)
        self.assertEqual(len(self.c.search('Locate')),8)

    @unittest.skipUnless(os.getenv('FORGEPAD_LIVE_WASI')=='1','live WASI')
    def test_real_modules(self):
        for folder,name in [('clamp','index.js'),('is-positive','index.js'),('is-natural-number','index.js'),('last','array-last.ts'),('multiple','multiple.rb'),('numeric','index.js'),('serialize','json.lua'),('duration','ms.js')]:
            path=Path(__file__).resolve().parents[1]/'examples'/folder
            with self.subTest(folder=folder, name=name), Client(path,state=self.root.parent/'state') as c:
                check=script_validator(c._project,name,name.split('.')[1])
                self.assertIsNone(check(c._project.read(name)))
                self.assertIn(check.summary,('5 checks','6 checks','8 checks','9 checks','13 checks'))

    @unittest.skipUnless(os.getenv('FORGEPAD_LIVE_WASI')=='1','live WASI')
    def test_limits(self):
        for profile,code,tests in [
            ('js','module.exports=typeof process','check(subject,"undefined");check(typeof require,"undefined")'),
            ('lua','return io.open("/app/file","w")','check(subject,nil)')]:
            def run(t):
                try:
                    return run_snapshot(bundle(profile,code,t),30,script=profile)
                except RuntimeError as exc:
                    raise RuntimeError(f"{profile} worker error: {exc}") from exc
            self.assertIsNone(run(tests))
            self.assertTrue(run('check(1,2)'))
            self.assertTrue(run('x=1'))
            self.assertTrue(run('while(true){}' if profile=='js' else 'while true do end'))
