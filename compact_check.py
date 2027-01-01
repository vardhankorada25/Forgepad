"""Check compact local repairs on four historical behavior changes."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('holoviews', ('1.16.0', 'c49a948cd77d92f925d0a57379c281a074134215af65969dd0a0c657c79a8ae4'),
     ('1.20.0', 'dc810b6790e1dd2c90f16406b292e08db10efa377b2554e46755a130e12044c5'),
     "holoviews/ipython/preprocessors.py", "strip_magics",
     "Remove both cell and line magics from notebook source. Drop every line beginning with a percent sign and preserve ordinary lines.",
     "", r"self.assertEqual(fn('%%time\nx=3'),'x=3')",
     r"""self.assertEqual(fn('start\n%pwd\n%%bash\nend'),'start\nend')
self.assertEqual(fn('x % y\n  %literal'),'x % y\n  %literal')
self.assertEqual(fn('%%time'),'')"""),
    ('pymatgen', ('2023.12.18', 'd01c60c7b39d734d416091e6b698b45348b7dea103143ed2db588c5dbe126d52'),
     ('2025.1.24', 'aa180d66df213fc6cf17cacf33db6fa3cd755decbcc81acd26913bd599b8ca03'),
     "pymatgen/io/abinit/abitimer.py", "alternate",
     "Interleave all input iterables as before but raise ValueError for unequal lengths instead of silently truncating. Support generators.",
     "", "self.assertRaises(ValueError,fn,[1],[2,3])",
     """self.assertRaises(ValueError,fn,iter([1,2]),iter([4]))
self.assertEqual(fn([1,2],iter([3,4]),'ab'),[1,3,'a',2,4,'b'])
self.assertEqual(fn([],[]),[])"""),
    ('plotnine', ('0.10.1', 'bac216d71b04ea4e084a529c08716a981fe073c8fcdafa7643043935d7b7fa9d'),
     ('0.14.1', '66b53d73211d11e12173ef7920a5127a4acc896d2c086c9c8bab378b93ad6d39'),
     "plotnine/stats/distributions.py", "get",
     "When a distribution is missing, explicitly chain the PlotnineError from the caught AttributeError. Keep the message and successful lookups unchanged.",
     """class stats:
    norm=42
class PlotnineError(Exception):
    pass
""", """with self.assertRaises(PlotnineError) as caught:
    fn('absent')
self.assertIsInstance(caught.exception.__cause__,AttributeError)""",
     """with self.assertRaises(PlotnineError) as caught:
    fn('another')
self.assertIs(caught.exception.__cause__,caught.exception.__context__)
self.assertIsInstance(caught.exception.__cause__,AttributeError)
self.assertEqual(str(caught.exception),"Unknown distribution 'another'")
self.assertEqual(fn('norm'),42)"""),
    ('mne', ('1.3.1', '805bf8e9e99f3fc5e11d504c8f200963cc489b6614cdd3e93227f818f7fdcbe8'),
     ('1.9.0', 'c26da9ac59bce963c5b25a3be9f5f61dd128f980cdc178a6fceef27743734306'),
     "mne/io/edf/edf.py", "_find_tal_idx",
     "Migrate the annotation channel lookup from removed NumPy in1d to its isin replacement. Preserve matching indices and their order.",
     """class np:
    def isin(items,values):
        return [x in values for x in items]
    def where(mask):
        return ([i for i,x in enumerate(mask) if x],)
""", "self.assertEqual(fn(['EEG','EDF Annotations']),[1])",
     """self.assertEqual(fn(['BDF Annotations','a','EDF Annotations','BDF Annotations']),[0,2,3])
self.assertEqual(fn([]),[])
self.assertEqual(fn(['edf annotations','X']),[])"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] == "mne":
        case = (*case[:3], "AttributeError:", *case[4:])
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
                                  automatic=True, attempts=args.attempts)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
