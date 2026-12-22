"""Exercise local inference exhaustion without using an external provider."""
from pathlib import Path
import sys
import tempfile
import shutil
import uuid

from offline_test import connections, restrict


def main():
    sys.addaudithook(restrict)
    from forgepad import Client
    folder = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    folder.mkdir()
    try:
        root = Path(folder) / "project"
        root.mkdir()
        with Client(root, state=Path(folder) / "state", model="qwen2.5-coder:0.5b",
                    max_local_requests=1) as client:
            if not client.ask("Answer with just the number two.").strip() or not connections:
                raise RuntimeError("No local answer")
            count = len(connections)
            try:
                client.ask("This must never reach the server.")
            except PermissionError as exc:
                if str(exc) != "Local generation limit reached":
                    raise
            else:
                raise RuntimeError("Local request exceeded the limit")
            if len(connections) != count or client.local_requests_left != 0:
                raise RuntimeError("Limit check made a network request")
            print("First generation completed. Second blocked before connecting.")
    finally:
        shutil.rmtree(folder)


if __name__ == "__main__":
    main()
