"""Measure file and symbol retrieval without running downloaded packages."""
import argparse
from pathlib import Path
import re
import shutil
import tempfile
import uuid

from fallback_check import CASES
from forgepad import Client
from release_check import package


QUERIES = {
    "click": [
        ("cached stream function", "_make_cached_stream_func", "_compat.py"),
        ("echo with color", "secho", "termui.py"),
        ("read a getchar", "getchar", "termui.py"),
        ("resolve command", "resolve_command", "core.py"),
    ],
    "tqdm": [
        ("linux screen shape", "_screen_shape_linux", "utils.py"),
        ("format elapsed interval", "format_interval", "std.py"),
        ("format progress meter", "format_meter", "std.py"),
        ("process map", "process_map", "contrib/concurrent.py"),
    ],
    "urllib3": [
        ("get content decoder", "_get_decoder", "response.py"),
        ("parse URL", "parse_url", "util/url.py"),
        ("make request headers", "make_headers", "util/request.py"),
        ("connection from URL", "connection_from_url", "poolmanager.py"),
    ],
}


def evaluate(name, files):
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    root = base / "src"
    root.mkdir(parents=True)
    try:
        for path, source in files.items():
            if not re.fullmatch(r"(?:\w+/)*\w+\.py", path, re.ASCII):
                raise ValueError("Unexpected Python path")
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(source.encode())
        with Client(root, state=base/"state") as client:
            scores = []
            for query, symbol, suffix in QUERIES[name]:
                path = f"{name}/{suffix}"
                if not re.search(r"\bdef " + re.escape(symbol) + r"\(", files[path]):
                    raise ValueError("Invalid target " + symbol)
                paths = [p for p, _ in client.search(query)]
                try:
                    found, location = client.locate(query)
                except ValueError:
                    found, location = "", ""
                hit = found == symbol and location.startswith(path + ":")
                print(name, query, "=>", found, location, hit)
                scores.append((path in paths[:3], hit))
            return scores
    finally:
        shutil.rmtree(base)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    scores = []
    for case in CASES:
        name = case[0]
        scores.extend(evaluate(name, package(name, *case[4], args.cache)))
    print("Top three files", sum(f for f, _ in scores), "first symbol",
          sum(s for _, s in scores), "out of", len(scores))
