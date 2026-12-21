"""Real local inference on a disposable fixture. Never execute generated code."""
import argparse
import ast
import json
import os
from pathlib import Path
import uuid, tempfile, shutil
import time
from forgepad.core import Project, diff
from forgepad.provider import Provider, DEFAULT

parser = argparse.ArgumentParser()
parser.add_argument("--model", default=DEFAULT)
args = parser.parse_args()
os.environ.pop("FORGEPAD_KEY", None)
provider = Provider()
folder = Path(tempfile.gettempdir()) / uuid.uuid4().hex
folder.mkdir()
try:
    root = Path(folder)/"sample"
    root.mkdir()
    project = Project(root, Path(folder)/"state")
    source = "def add(a, b):\n    return a - b\n"
    name = "maths.py"
    (root/name).write_bytes(source.encode())
    start = time.perf_counter()
    before, result, tokens = project.ask(provider, args.model,
        "Fix add so it returns the sum of a and b. Keep only this function.", name, True)
    print(diff(name, before, result))
    expected = ast.parse(source.replace(" - ", " + "))
    if ast.dump(ast.parse(result)) != ast.dump(expected):
        raise SystemExit("Fixture failed: expected exactly the addition function")
    project.save(name, before, result)
    project.db.close()
    project = Project(root, Path(folder)/"state")
    if project.read(name) != result or not project.history():
        raise SystemExit("Persistence failed")
    project.save(name, *project.undo_pair(name))
    if project.read(name) != source:
        raise SystemExit("Restore failed")
    project.db.close()
    print(json.dumps(dict(model=args.model, seconds=round(time.perf_counter()-start, 2),
                          tokens=tokens, metrics=provider.performance, passed=True)))

finally:
    if "project" in globals():
        project.db.close()
    shutil.rmtree(folder)
