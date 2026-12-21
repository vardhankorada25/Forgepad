"""Offline comparison on locally supplied more-itertools releases. No host project imports."""
import ast
import json
from pathlib import Path
import sys
import tempfile
import time
import uuid
import shutil
from forgepad import Client
from forgepad.wasi import run_snapshot
from offline_test import restrict

# function, buggy release, fixed release, local import shim, task, test body
CASES = [
("partition","8.0.2","8.1.0","from itertools import tee",
 "Support pred=None using truthiness. Preserve lazy evaluation and iterator ordering.",
 """a,b=partition(None,[0,2,'',3])
self.assertEqual(list(a),[0,''])
self.assertEqual(list(b),[2,3])
a,b=partition(lambda x:x%2,range(4))
self.assertEqual(list(b),[1,3])
self.assertEqual(list(a),[0,2])"""),
("exactly_n","10.8.0","11.0.0","from itertools import islice\ndef ilen(it): return sum(1 for x in it)",
 "Negative n must return False without consuming items. Keep other behavior.",
 """it=iter([2,3])
self.assertFalse(exactly_n(it,-2))
self.assertEqual(next(it),2)
self.assertTrue(exactly_n([0,False],0))
self.assertTrue(exactly_n([0,1,2],2))
self.assertFalse(exactly_n([1,2],1))
self.assertTrue(exactly_n([1,2],1,lambda x:x>1))"""),
("sliced","11.1.0","11.2.0","from itertools import takewhile,count",
 "Reject negative slice sizes with ValueError at call time. Preserve strict mode.",
 """with self.assertRaises(ValueError): sliced('abc',-1)
self.assertEqual(list(sliced('abcdefg',3)),['abc','def','g'])
self.assertEqual(list(sliced('abc',0)),[])
with self.assertRaises(ValueError): list(sliced([1,2,3],2,strict=True))"""),
("split_after","9.0.0","9.1.0","",
 "Do not yield an empty trailing group when maxsplit is reached on the last item.",
 """self.assertEqual(list(split_after([0,1],bool,1)),[[0,1]])
self.assertEqual(list(split_after([1,2,3],bool,1)),[[1],[2,3]])
self.assertEqual(list(split_after([1,2],bool,0)),[[1,2]])
self.assertEqual(list(split_after([1,2],bool)),[[1],[2]])"""),
("zip_broadcast","8.10.0","8.11.0",
 """from itertools import repeat,zip_longest
from operator import itemgetter
_marker=object()
class UnequalIterablesError(ValueError): pass""",
 "In strict mode raise UnequalIterablesError for different iterable lengths in either order while broadcasting scalars.",
 """with self.assertRaises(UnequalIterablesError): list(zip_broadcast([1,2],[3],strict=True))
with self.assertRaises(UnequalIterablesError): list(zip_broadcast([3],[1,2],strict=True))
self.assertEqual(list(zip_broadcast('a',[1,2],strict=True)),[('a',1),('a',2)])
self.assertEqual(list(zip_broadcast(1,2)),[(1,2)])
self.assertEqual(list(zip_broadcast([1,2],[3])),[(1,3)])""")
]


def extract(root, version, name):
    for module in ('recipes.py','more.py'):
        raw = (root/('more'+version)/module).read_text(encoding='utf8')
        for f in ast.parse(raw).body:
            if isinstance(f, ast.FunctionDef) and f.name == name:
                if ast.get_docstring(f):
                    f.body.pop(0)
                return ast.unparse(f)
    raise ValueError(name)


def main(root, attempts=1):
    sys.addaudithook(restrict)
    for fn, old, new, imports, task, body in CASES:
        start = time.monotonic()
        temp = Path(tempfile.gettempdir())/uuid.uuid4().hex
        temp.mkdir()
        try:
            repo = temp/"source"
            (repo/"tests").mkdir(parents=True)
            test = "import unittest\nfrom subject import *\nclass Regression(unittest.TestCase):\n def test_behavior(self):\n  "+body.replace("\n","\n  ")+"\n"
            (repo/"tests/test_issue.py").write_bytes(test.encode())
            broken = imports+"\n"+extract(root,old,fn)+"\n"
            target = repo/"subject.py"
            target.write_bytes(broken.encode())
            fixed = imports+"\n"+extract(root,new,fn)
            if fn == "zip_broadcast":
                fixed += "\n"+extract(root,new,"_zip_equal")+"\n"+extract(root,new,"_zip_equal_generator")
            error = run_snapshot({"tests/test_issue.py":test,"subject.py":fixed},60)
            if error:
                raise RuntimeError(error)
            print(fn, "upstream fix passed", flush=True)
            for tag in ("1.5b","0.5b"):
                checks = []
                tick = time.monotonic()
                with Client(repo, state=temp/"state", model="qwen2.5-coder:"+tag) as client:
                    try:
                        change = client.debug("subject.py", task+" Only make the minimal change.",
                            profile="wasi", symbol=fn, approve_wasi=lambda *_:True, attempts=attempts, on_check=checks.append)
                        result = "pass" if change and checks[-1] is None and len(checks)>1 else "invalid baseline"
                    except Exception as exc:
                        result = str(exc)[:140]
                    if not checks or not checks[0] or "ImportError" in checks[0]:
                        raise RuntimeError("Invalid baseline "+repr(checks))
                    if target.read_bytes()!=broken.encode():
                        raise RuntimeError("Source changed")
                    print(json.dumps(dict(name=fn,model=tag,seconds=round(time.monotonic()-tick,2),
                          method=client.repair_method,result=result,checks=len(checks),usage=client.usage)),flush=True)
        finally:
            shutil.rmtree(temp)

if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv)>2 else 1)
