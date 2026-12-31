"""Three-attempt complete-module set. Use identical fixtures for installed SDK comparisons."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ("sqlglot", ("18.0.0","ed3edbde98bdfd5752ca765c788fcc9bdc7342a19cbd3058120175e93eec32f3"),
     ("26.0.0","1ee9b285e3138c2642a5670c0dbec9afd01860246837788b0f3d228aa6aff619"),
     "sqlglot/dialects/dialect.py", "no_safe_divide_sql",
     "Preserve operator precedence in generated SQL by parenthesizing each operand everywhere it occurs, including the zero guard.",
     """class Generator:
    def sql(self, expression, key):
        return expression[key]
g=Generator()
""", """self.assertEqual(fn(g,dict(this='a+b',expression='c-d')), 'IF((c-d) <> 0, (a+b) / (c-d), NULL)')""",
     """for x,y in [('v','k'),('1 + 3','x * 4'),('SUM(a)','(v + 1)')]:
    self.assertEqual(fn(g,dict(this=x,expression=y)),f'IF(({y}) <> 0, ({x}) / ({y}), NULL)')"""),
    ("pyglet", ("2.0.0","42dca924cef1f7b7027dddadd7bd9f3568203952fb60784dea8ad0ad86a16124"),
     ("2.1.3","5a7eaf35869ecf7451fb49cc064c4c0e9a118eaa5e771667c607125b13f85e33"),
     "pyglet/font/__init__.py","have_font",
     "Check the supplied _user_fonts registry before querying the existing system font provider. Skip the system query for local hits.",
     """class System:
    def __init__(self): self.calls=[]
    def have_font(self, name):
        self.calls.append(name)
        return name=='Mono'
_font_class=_system_font_class=System()
_user_fonts={'Sketch','Ink'}
""", "self.assertTrue(fn('Sketch'))",
     """self.assertTrue(fn('Ink'))
self.assertEqual(_font_class.calls,[])
self.assertTrue(fn('Mono'))
self.assertFalse(fn('Missing'))
self.assertEqual(_font_class.calls,['Mono','Missing'])"""),
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    args = parser.parse_args()
    rows = [prepare(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        scores = [evaluate(c, old, old[c[4]], args.model, evidence=True, automatic=True, attempts=3)
                  for c, old, _ in rows]
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
