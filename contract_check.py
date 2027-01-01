"""Compare optional contract rebuilding with standard repairs on pinned snapshots."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('openai', ('1.40.0', 'eb6909abaacd62ef28c275a5c175af29f607b40645b0a49d2856bbed62edb2e7'), ('1.90.0', 'e5dcb5498ea6b42fec47546d10f1bcc05fb854219a7d953a5ba766718b212a02'),
     "openai/_models.py", "is_basemodel_type",
     "Non-class inputs must return False instead of raising. Preserve origin resolution and recognition of both model families.",
     """import inspect
class BaseModel: pass
class GenericModel: pass
class Child(BaseModel): pass
def get_origin(value): return getattr(value,'origin',None)
""", """self.assertFalse(fn(17))""",
     """self.assertFalse(fn(None))
self.assertFalse(fn(str))
self.assertTrue(fn(Child))
self.assertTrue(fn(GenericModel))
self.assertTrue(fn(type('Alias',(),{'origin':Child})))
self.assertFalse(fn(type('Bad',(),{'origin':42})))"""),
    ('textual', ('0.60.0', 'be7870ed12014cf7a91ea9f96a3c49b1a52f93e0e76686a5fa276951d65867a7'), ('1.0.0', '2d4a701781c05104925e463ae370c630567c70c2880e92ab838052e3e23c986f'),
     "textual/_callback.py", "count_parameters",
     "Count remaining unbound parameters of partial callables, including keyword bindings. Preserve ordinary and bound method counts.",
     """from functools import partial
from inspect import signature
def _count_parameters(f): return len(signature(f).parameters)
def total(a,b,c): return a+b+c
class Box:
    def method(self,x,y): pass
""", """self.assertEqual(fn(partial(total,1)),2)""",
     """self.assertEqual(fn(partial(total,c=2)),2)
self.assertEqual(fn(partial(total,1,c=0)),1)
self.assertEqual(fn(total),3)
self.assertEqual(fn(Box().method),2)
self.assertEqual(fn(partial(total,1,2,3)),0)"""),
    ('pydantic', ('2.5.0', '7ce6e766c456ad026fe5712f7bcf036efc34bd5d107b3e669ef7ea01b3a9050c'), ('2.11.0', 'd52535bb7aba33c2af820eaefd866f3322daf39319d03374921cd17fbbdf28f9'),
     "pydantic/alias_generators.py", "to_snake",
     "Handle hyphen-separated words and acronym boundaries in snake case conversion. Retain camel case and numeric word boundaries.",
     """import re
""", """self.assertEqual(fn('user-name'),'user_name')""",
     """self.assertEqual(fn('HTTPServer'),'http_server')
self.assertEqual(fn('userID'),'user_id')
self.assertEqual(fn('foo2Bar'),'foo_2_bar')
self.assertEqual(fn('XMLParser-name'),'xml_parser_name')
self.assertEqual(fn(''), '')"""),
    ('datasets', ('2.14.0', '93081cc3d9d0ce860c81f950a3ba23d24704da2eacbe2722092ef4f6ae0ada96'), ('3.6.0', '25000c4a2c0873a710df127d08a202a06eab7bf42441a6bc278b499c2f72cd1b'),
     "datasets/filesystems/__init__.py", "is_remote_filesystem",
     "Determine whether the filesystem is remote by local filesystem class membership. Protocol labels can be misleading.",
     """class LocalFileSystem:
    protocol=('file','local')
class Remote:
    protocol='file'
""", """self.assertFalse(fn(LocalFileSystem()))""",
     """class Child(LocalFileSystem): pass
self.assertTrue(fn(Remote()))
self.assertFalse(fn(Child()))
self.assertTrue(fn(type('Cloud',(),{'protocol':'s3'})()))"""),
    ('huggingface_hub', ('0.23.0', '075c30d48ee7db2bba779190dc526d2c11d422aed6f9044c5e2fdc2c432fdb91'), ('0.34.0', '29737225f21dcc5c6b41bc9ab1073e65f9a2f84ecf9ad0a0c2fb92ae8cee173f'),
     "huggingface_hub/utils/_typing.py", "is_jsonable",
     "Allow any JSON scalar as a dictionary key. Preserve recursive value checks and rejection of unsupported keys.",
     """_JSON_SERIALIZABLE_TYPES=(str,int,float,bool,type(None))
""", """self.assertTrue(fn({1:'one'}))""",
     """self.assertTrue(fn({None:[{2.5:True}]}))
self.assertTrue(fn({False:'no'}))
self.assertFalse(fn({('bad',):0}))
self.assertFalse(fn({2:object()}))
self.assertTrue(fn(['word',None,3]))"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] == "openai":
        case = (*case[:3], "TypeError:", *case[4:])
    for files in (old, new):
        # Retain the target and loader. Bound other modules deterministically.
        for name in sorted(set(files) - {case[4], "tests/fixture_loader.py"})[298:]:
            del files[name]
    return case, old, new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    parser.add_argument("--attempts", type=int, choices=[3, 4], default=3)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        enabled = not args.baseline
        print("rebuild_from_test", enabled, flush=True)
        scores = []
        for case, old, _ in rows:
            try:
                passed = evaluate(case, old, old[case[4]], args.model, evidence=True,
                                  automatic=True, attempts=args.attempts, rebuild=enabled)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
