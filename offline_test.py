"""Local acceptance test. Run as a separate process, with no external socket access."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import uuid
from unittest.mock import patch

connections = []


def restrict(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
        address = args[:2] if event == "socket.getaddrinfo" else args[-1]
        if address[:2] != ("127.0.0.1", 11434):
            raise PermissionError("Only local Ollama is allowed")
        if event == "socket.connect":
            connections.append(address)


def run():
    sys.addaudithook(restrict)
    os.environ.pop("FORGEPAD_KEY", None)
    # Keep this guard in place from the very first Forgepad import.
    from forgepad.__main__ import main
    from forgepad.core import Project
    from forgepad.provider import DEFAULT, Provider
    import socket
    try:
        socket.getaddrinfo("example.invalid", 443)
    except PermissionError:
        pass
    else:
        raise RuntimeError("DNS guard failed")
    try:
        sys.audit("socket.connect", None, ("192.0.2.1", 443))
    except PermissionError:
        pass
    else:
        raise RuntimeError("External socket guard failed")
    try:
        Provider("https://example.invalid/v1", True).models()
    except ValueError:
        pass
    else:
        raise RuntimeError("Missing credential accepted")
    temp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    temp.mkdir()
    os.environ["FORGEPAD_HOME"] = str(temp/"state")
    repo = temp/"sample"
    repo.mkdir()
    target = repo/"calculator.py"
    original = "def add(a, b):\n    return a - b\n\ndef multiply(a, b):\n    return a + b\n"
    target.write_bytes(original.encode())
    (repo/"forgepad.cases.json").write_text(json.dumps([
        ["add", [3, 2], 5], ["multiply", [3, 2], 6],
        ["add", [-1, 8], 7], ["multiply", [-1, 8], -8]]))
    start = time.perf_counter()
    try:
        args = ["forgepad", "--root", str(repo), "debug", target.name,
                "Fix add to return a + b and multiply to return a * b. "
                "Keep only the two function definitions. No assertions, tests or examples.",
                "--attempts", "3", "--test", "cases"]
        # Auto-approval is restricted to this disposable fixture and fixed validator.
        with patch.object(sys, "argv", args), patch("builtins.input", return_value="yes"):
            code = main()
        project = Project(repo)
        try:
            history = project.history(50)
            checks = [body for role, body, *_ in history if role == "check"]
            if code or not checks or not checks[-1].startswith("exit 0") or not connections:
                raise RuntimeError("Local repair failed")
            before, after = project.db.execute(
                "SELECT before,after FROM snapshots WHERE project=? ORDER BY id LIMIT 1",
                (project.key,)).fetchone()
            if after != project.read(target.name) or after == original:
                raise RuntimeError("Saved repair does not match the persisted snapshot")
            if before != original:
                raise RuntimeError("Original snapshot lost")
            project.db.close()
            project = Project(repo)
            undo = project.undo_pair(target.name)
            if undo != (after, original):
                raise RuntimeError("Could not recover undo state after reopening")
            project.save(target.name, *undo)
            if target.read_bytes() != original.encode():
                raise RuntimeError("Restore failed")
            print(json.dumps(dict(model=DEFAULT, loopback_connections=len(connections),
                                  first_failure_repaired=len(checks)>1 and checks[0].startswith('exit 1'), checks=len(checks),
                                  seconds=round(time.perf_counter()-start,2),
                                  tokens=sum(r[3] for r in history), restored=True)))
        finally:
            project.db.close()
    finally:
        shutil.rmtree(temp)


if __name__ == "__main__":
    run()
