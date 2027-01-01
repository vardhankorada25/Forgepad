"""Compare optional structured body edits with standard repairs on pinned snapshots."""
from pathlib import Path
import argparse
import sys

from forgepad import __version__
from module_pairs_check import prepare, controls, evaluate, restrict

DATA = [
    ('dvc', ('2.40.0', '2b5f6c50229d3ed6c6ffbbaf92b270839c8fbb743dfa065eb6e3cb9258cc9473'),
     ('3.59.0', '0ad3f8281143dc53b9fa72675248be979f1f3819bc841258e87523e20344dda3'),
     "dvc/dvcfile.py", "is_valid_filename",
     "Stop accepting the legacy Dvcfile basename. Keep .dvc suffixes and pipeline files valid.",
     """import os
DVC_FILE='Dvcfile'
PIPELINE_FILE=PROJECT_FILE='dvc.yaml'
DVC_FILE_SUFFIX='.dvc'
""", "self.assertFalse(fn('Dvcfile'))",
     """self.assertFalse(fn('dir/Dvcfile'))
self.assertTrue(fn('dir/data.dvc'))
self.assertTrue(fn('dir/dvc.yaml'))
self.assertFalse(fn('dvc.yaml.bak'))"""),
    ('optuna', ('3.1.0', 'f79e2c2747bbf2779b1ab21de0ff553218159c36695326e8d6f2889db7d5c2a0'),
     ('4.2.0', '539a47fda44104eb2b879c883d4640704b482df416ae99d0f24505f6e2280c28'),
     "optuna/study/_multi_objective.py", "_normalize_value",
     "Missing objective values must normalize to positive infinity in either direction. Keep the sign convention for real values.",
     """class StudyDirection:
    MAXIMIZE=1
    MINIMIZE=2
""", "self.assertEqual(fn(None,StudyDirection.MAXIMIZE),float('inf'))",
     """self.assertGreater(fn(None,StudyDirection.MAXIMIZE),1e20)
self.assertEqual(fn(None,StudyDirection.MINIMIZE),float('inf'))
self.assertEqual(fn(-3,StudyDirection.MAXIMIZE),3)
self.assertEqual(fn(5,StudyDirection.MINIMIZE),5)"""),
    ('sentry_sdk', ('1.20.0', '0ad6bbbe78057b8031a07de7aca6d2a83234e51adc4d436eaf8d8c697184db71'),
     ('2.24.0', '7150cfe61dfd37d30b33d8d6b153d25e14c69bbcf6f4a98ffc97e92de88be215'),
     "sentry_sdk/tracing_utils.py", "has_tracing_enabled",
     "When options is None return False. Preserve tracing enablement and sampling logic for dictionaries.",
     "", "self.assertFalse(fn(None))",
     """self.assertTrue(fn({'traces_sample_rate':0.2}))
self.assertFalse(fn({'enable_tracing':False,'traces_sampler':str}))
self.assertFalse(fn({}))
self.assertTrue(fn({'traces_sampler':int}))
self.assertIs(fn(None),False)"""),
    ('pyinfra', ('2.5', '5cb10e92c876f7ce106e669bf359580aae65ad263a90953e6ebe315574d4297a'),
     ('3.2', 'ca8e6f4b51031b3b56b4ab6e7ce4cb749530ec92d6ba22f1f2657e2d20231416'),
     "pyinfra/connectors/terraform.py", "_flatten_dict_gen",
     "Include intermediate dictionary entries as well as their flattened children. Emit each parent before its descendants.",
     """def _flatten_dict(d,parent_key,sep):
    return dict(fn(d,parent_key,sep))
""", """self.assertEqual(list(fn({'a':{}},'', '.')),[('a',{})])""",
     """data={'a':{'b':{'c':3}},'x':1}
self.assertEqual(list(fn(data,'p','/')),[('p/a',data['a']),('p/a/b',{'c':3}),('p/a/b/c',3),('p/x',1)])
self.assertEqual(list(fn({},'', ':')),[])"""),
]


def bounded(row, cache):
    case, old, new = prepare(row, cache)
    if case[0] == "sentry_sdk":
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
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    rows = [bounded(row, args.cache) for row in DATA]
    sys.addaudithook(restrict)
    print("SDK", __version__, flush=True)
    for row in rows:
        controls(*row)
    if not args.controls_only:
        enabled = not args.baseline
        print("body_only", enabled, flush=True)
        scores = []
        for case, old, _ in rows:
            try:
                passed = evaluate(case, old, old[case[4]], args.model, evidence=True,
                                  automatic=True, attempts=args.attempts, body_only=enabled)
            except TimeoutError:
                print(case[0], "timeout", flush=True)
                passed = False
            scores.append(passed)
        print(args.model, sum(scores), "/", len(scores))
        raise SystemExit(int(not all(scores)))
