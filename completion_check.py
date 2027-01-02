"""Compare local function completion on historical changes."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [('reflex',
  ('0.5.0', 'cbb2278f37b7403ed87b4b7f6207a5aaf50d06e83acff7721db9076acaa14f29'),
  ('0.7.0', 'e18c2c888cd9a63d37eb63a8cde3e59c161463b2f724e1254a51db720c9f583e'),
  'reflex/utils/format.py',
  'format_library_name',
  'Keep HTTPS URLs intact even when they contain version markers. Continue removing versions from '
  'package names.',
  '',
  "self.assertEqual(fn('https://cdn.example/pkg@2'),'https://cdn.example/pkg@2')",
  "for url in ('https://a/@org/lib@3/file','https://b/data'):\n"
  '    self.assertEqual(fn(url),url)\n'
  "self.assertEqual(fn('@team/pkg@1'),'@team/pkg')\n"
  "self.assertEqual(fn('lib@3'),'lib')\n"
  "self.assertEqual(fn('lib'),'lib')"),
 ('gluonts',
  ('0.12.0', 'ff5f5dcf45af876dca76f39ee91fdaa38ce5df191c204c0bfda41144b7cd491a'),
  ('0.16.0', '6260774b19c8b1908bf698e04f8f85a92715732dec6950da52b91be5544d456b'),
  'gluonts/evaluation/metrics.py',
  'coverage',
  'Include observations equal to the forecast when computing coverage. Return a native float.',
  'class Values(list):\n'
  '    def __lt__(self, y): return [x<y for x in self]\n'
  '    def __le__(self, y): return [x<=y for x in self]\n'
  'class Metric(float): pass\n'
  'class np:\n'
  '    def mean(xs): return Metric(sum(xs)/len(xs))\n',
  'self.assertEqual(fn(Values([0,1]),1),1.0)',
  'for data,cut,expected in [([2,3,4,4],3,0.5),([2],1,0.),([-1],-1,1.)]:\n'
  '    score=fn(Values(data),cut)\n'
  '    self.assertEqual(score,expected)\n'
  '    self.assertIs(type(score),float)'),
 ('transformers',
  ('4.35.0', '45aa9370d7d9ba1c43e6bfa04d7f8b61238497d4b646e573fd95e597fe4040ff'),
  ('4.44.0', 'ea0ff72def71e9f4812d9414d4803b22681b1617aa6f511bd51cfff2b44a6fca'),
  'transformers/image_transforms.py',
  'convert_to_rgb',
  'Avoid copying images already in RGB mode. Keep non-image inputs unchanged and convert other '
  'image modes to RGB.',
  'from types import SimpleNamespace as NS\n'
  'def requires_backends(*args): pass\n'
  'class Image:\n'
  '    def __init__(self,mode): self.mode=mode\n'
  '    def convert(self,mode): return type(self)(mode)\n'
  'PIL=NS(Image=NS(Image=Image))\n',
  "x=Image('RGB')\nself.assertIs(fn(x),x)",
  'class Child(Image):pass\n'
  "x=Child('RGB')\n"
  'self.assertIs(fn(x),x)\n'
  "y=Image('RGBA')\n"
  "self.assertEqual(fn(y).mode,'RGB')\n"
  "self.assertEqual(y.mode,'RGBA')\n"
  'a=[]\n'
  'self.assertIs(fn(a),a)'),
 ('pycaret',
  ('3.0.0', '55242850de39aad5887082f40cf646ea8bd1a3ee8afc188206801bfb6b27291d'),
  ('3.3.2', '61066b85b3a51944d61110ca3575d2f5d29f403aecc073a281765adeda3f5dcb'),
  'pycaret/utils/generic.py',
  'get_model_name',
  'When unwrapping a model reaches a string placeholder, use the last estimator for naming just as '
  'for None. Preserve named registry entries.',
  'def get_model_id(e,registry):return None\n'
  'class Wrapper:\n'
  '    def __init__(self,value): self.value=value\n'
  "    def get_params(self): return {'estimator':self.value}\n",
  "self.assertEqual(fn(Wrapper('drop'),{}),'Wrapper')",
  'class Outer(Wrapper):pass\n'
  "self.assertEqual(fn(Outer(Wrapper('auto')),{}),'Wrapper')\n"
  "self.assertEqual(fn(Outer(None),{}),'Outer')\n"
  "self.assertEqual(fn(Outer(23),{}),'int')\n"
  "self.assertEqual(fn('m',{'m':type('M',(),{'name':'Tree'})}),'Tree')"),
 ('diffusers',
  ('0.22.0', '85d183e7c8bfb01ba3415a6d6e470bc920796cb724584cd2aee9038cfa93fe25'),
  ('0.32.0', '81d878e9fb6515c3155d3698168102d637b86ccad8bba44c418fefb6b5ed5428'),
  'diffusers/utils/peft_utils.py',
  'scale_lora_layers',
  'Skip scaling entirely for a weight of 1.0. Continue scaling only tuner layers for other '
  'weights.',
  'import sys,types\n'
  'class Layer:\n'
  '    def __init__(self): self.calls=[]\n'
  '    def scale_layer(self,w): self.calls.append(w)\n'
  "sys.modules['peft.tuners.tuners_utils']=types.SimpleNamespace(BaseTunerLayer=Layer)\n"
  'class Model:\n'
  '    def __init__(self): self.layer=Layer()\n'
  '    def modules(self): return [object(),self.layer]\n',
  'm=Model()\nfn(m,1.0)\nself.assertEqual(m.layer.calls,[])',
  'm=Model()\nfor w in (0,1,-1,0.5,1): fn(m,w)\nself.assertEqual(m.layer.calls,[0,-1,0.5])'),
 ('awswrangler',
  ('3.4.0', '9fb10d8bea5b1e500ba17c930638eeca074b628a128e201b5774f1a9c0db831b'),
  ('3.11.0', 'ca7a1027a33a8c8fcc140e30b5fb284e20e8ee2f74069e0e84d8a4d5cc788a12'),
  'awswrangler/_data_types.py',
  'athena2redshift',
  'Map Athena binary columns to Redshift VARBYTE. Retain case-insensitive matching and existing '
  'conversions.',
  'class exceptions:\n    UnsupportedType=ValueError\n',
  "self.assertEqual(fn('binary'),'VARBYTE')",
  "self.assertEqual(fn('BiNaRy',30),'VARBYTE')\n"
  "self.assertEqual(fn('string',13),'VARCHAR(13)')\n"
  "self.assertEqual(fn('int'),'INTEGER')\n"
  "with self.assertRaises(ValueError): fn('binaryx')"),
 ('pyvista',
  ('0.40.0', 'b91eea090954cf1980aab170ce93f92d4673c1217556ddb813eafc91f6663bec'),
  ('0.45.0', 'db11c1246c5f1a252dc5d83ec6491954ae7eae8b7b5b47c0cb8216c99c97bff0'),
  'pyvista/examples/examples.py',
  'load_airplane',
  'Load the airplane through the shared _dataset_airplane loader using its load method. Return the '
  'loaded object.',
  'class Loader:\n'
  '    def __init__(self): self.data=object()\n'
  '    def load(self): return self.data\n'
  '_dataset_airplane=Loader()\n'
  "planefile='plane'\n"
  'class pyvista:\n'
  '    def PolyData(path):return path\n',
  'self.assertIs(fn(),_dataset_airplane.data)',
  'for item in ([],{},object()):\n    _dataset_airplane.data=item\n    self.assertIs(fn(),item)')]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] == "awswrangler":
        case = (*case[:3], "ValueError:", *case[4:])
    for files in (old, new):
        # Retain the target and loader. Bound other modules deterministically.
        for name in sorted(set(files) - {case[4], "tests/fixture_loader.py"})[298:]:
            del files[name]
    return case, old, new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b")
    parser.add_argument("--attempts", type=int, choices=[3, 4], default=3)
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        scores = []
        for case, old, _ in rows:
            try:
                passed = evaluate(case, old, old[case[4]], args.model, evidence=True,
                                  automatic=True, attempts=args.attempts,
                                  completion=not args.baseline)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
