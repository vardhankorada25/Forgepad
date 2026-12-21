"""Check the public SDK against Ollama without running generated code."""
import ast
from pathlib import Path
import shutil
import sys
import tempfile
import uuid

from forgepad import Client
from offline_test import restrict, connections


def validate(text):
    try:
        if ast.dump(ast.parse(text)) == ast.dump(ast.parse("def double(x): return x * 2")):
            return None
    except SyntaxError:
        pass
    return "Expected exactly def double(x): return x * 2"


def main():
    sys.addaudithook(restrict)
    tmp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    tmp.mkdir()
    try:
        root = tmp/"demo"
        root.mkdir()
        target = root/"calc.py"
        original = b"def double(x):\n    return x + 2\n"
        target.write_bytes(original)
        (root/"forgepad.cases.json").write_text('[["double",[3],6],["double",[-2],-4]]')
        with Client(root, state=tmp/"state") as client:
            change = client.debug(target.name, "Correct double to return x * 2. Return only the function.")
            if not change or target.read_bytes() != original or not connections:
                raise RuntimeError("Unexpected preview state")
            if not client.apply(change, approve=lambda p: validate(p.after) is None):
                raise RuntimeError("Repair declined")
            if validate(target.read_text()):
                raise RuntimeError("Invalid save")
            client.apply(client.undo(target.name), approve=lambda p: p.after == original.decode())
            if target.read_bytes() != original:
                raise RuntimeError("Restore failed")
            print("SDK repair, approved save and undo passed", change.tokens, "tokens")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
