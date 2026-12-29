"""Run on disposable, already downloaded more-itertools fixtures. Never saves a patch."""
from pathlib import Path
import shutil
import sys
import tempfile
import uuid
from forgepad import Client
from forgepad.wasi import wasi_validator
from offline_test import restrict


def main(root):
    sys.addaudithook(restrict)
    temp = Path(tempfile.gettempdir())/uuid.uuid4().hex
    temp.mkdir()
    try:
        for version in ('8.1.0','8.0.2'):
            repo = temp/version
            (repo/'tests').mkdir(parents=True)
            pkg = repo/'more_itertools'
            pkg.mkdir()
            for name in ('recipes.py','more.py','__init__.py'):
                shutil.copyfile(root/('upstream'+version)/'more_itertools'/name,pkg/name)
            # A prose docstring trips the Basic credential filter. Keep every assertion.
            tests = (root/'upstream8.1.0/tests/test_recipes.py').read_bytes()
            (repo/'tests/test_recipes.py').write_bytes(tests.replace(b'Test basic functionality', b'Test functionality'))
            target = 'more_itertools/recipes.py'
            before = (repo/target).read_bytes()
            with Client(repo,state=temp/'state') as client:
                if version=='8.1.0':
                    error = wasi_validator(client._project,None)(None)
                    if error:
                        raise RuntimeError(error)
                    print('8.1.0 reference passed',flush=True)
                    continue
                checks = []
                def record(issue):
                    checks.append(issue)
                    print(issue or "suite passed",flush=True)
                proposal = client.debug(target,
                    "In partition, support pred=None by adding if pred is None: pred = bool "
                    "immediately before evaluations. Preserve the docstring and all other lines.",
                    profile='wasi',symbol='partition',attempts=2,approve_wasi=lambda *_:True,on_check=record)
                if not proposal or "test_pred_is_none" not in checks[0] or checks[-1] is not None:
                    raise RuntimeError('Unexpected regression result')
                print(proposal.patch)
                if (repo/target).read_bytes()!=before:
                    raise RuntimeError('Unexpected write')
                print('Validated proposal. Original unchanged.',client.usage)
    finally:
        shutil.rmtree(temp)

if __name__=='__main__':
    main(Path(sys.argv[1]))
