"""Run against an installed wheel, inside a clean network-disabled container."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
import uuid


def offline(event, args):
    if event.startswith("socket."):
        raise PermissionError("No sockets in the isolated SDK check")


def phase(base, restore):
    sys.addaudithook(offline)
    from forgepad import Client
    from forgepad.provider import Provider
    root = base / "sample"
    target = root / "calc.py"
    before = "def add(a, b):\n    return a - b\n"
    after = before.replace("a - b", "a + b")
    if not restore:
        root.mkdir()
        target.write_bytes(before.encode())
        (root / "forgepad.cases.json").write_text(json.dumps([
            ["add", [1, 2], 3], ["add", [-3, 0], -3]]))
    with Client(root, state=base / "state") as client:
        if restore:
            proposal = client.undo(target.name)
            expected = before
        else:
            checks = []
            with patch.object(Provider, "generate", return_value=('```python\n' + after + '```', 0)):
                proposal = client.debug(target.name, "Correct addition", attempts=1, on_check=checks.append)
            if len(checks) != 2 or not checks[0] or checks[-1]:
                raise RuntimeError("Expected a failed check and successful repair")
            expected = after
        if not proposal or target.read_bytes() != proposal.before.encode():
            raise RuntimeError("Source changed before approval")
        if not client.apply(proposal, approve=lambda p: p.path == target.name and p.after == expected):
            raise RuntimeError("Unexpected proposal")
        if target.read_bytes() != expected.encode():
            raise RuntimeError("Unexpected saved source")


def main():
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    base.mkdir()
    try:
        for step in ("repair", "restore"):
            subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), step, str(base)],
                           check=True, timeout=30)
        print("Isolated SDK startup, simulated generation, validation and restart recovery passed")
    finally:
        shutil.rmtree(base)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    elif len(sys.argv) == 3 and sys.argv[1] in ("repair", "restore"):
        phase(Path(sys.argv[2]), sys.argv[1] == "restore")
    else:
        raise SystemExit("Run without arguments")
