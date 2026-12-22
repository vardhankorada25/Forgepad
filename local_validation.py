"""Evaluate source retrieval and local provider readiness without cloud calls."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile
import uuid

from forgepad import Client
from forgepad.provider import Provider, DEFAULT
from metadata_check import CASES
from offline_test import restrict
from release_check import package
from retrieval_check import QUERIES, evaluate


def retrieval(cache):
    QUERIES.update({
        "boltons": [
            ("find hashtags", "find_hashtags", "strutils.py"),
            ("atomic file save", "atomic_save", "fileutils.py"),
            ("strip ANSI colors", "strip_ansi", "strutils.py"),
            ("get module callables", "get_module_callables", "funcutils.py")],
        "pathspec": [
            ("iterate tree entries", "iter_tree_entries", "util.py"),
            ("register pattern", "register_pattern", "util.py"),
            ("lookup pattern", "lookup_pattern", "util.py"),
            ("check file match", "check_match_file", "util.py")],
        "more_itertools": [
            ("split before", "split_before", "more.py"),
            ("nth or last", "nth_or_last", "more.py"),
            ("all equal", "all_equal", "recipes.py"),
            ("pad none", "pad_none", "recipes.py")]
    })
    scores = []
    for case in CASES:
        name = case[0]
        scores.extend(evaluate(name.replace("-", "_"), package(name, *case[4], cache)))
    print("Top three files", sum(f for f, _ in scores), "first symbol",
          sum(s for _, s in scores), "out of", len(scores))


def local():
    sys.addaudithook(restrict)
    provider = Provider()
    for model in (DEFAULT, "qwen2.5-coder:0.5b"):
        info = provider.describe(model)
        print(model, info["context"], info["capabilities"])
        if not info["context"] or "completion" not in info["capabilities"]:
            raise RuntimeError("Missing model capability")
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    root = base / "project"
    root.mkdir(parents=True)
    try:
        with Client(root, state=base / "state") as client:
            for i in range(200):
                client._project.log("user", f"request-{i} " + "x"*500, tokens=2)
            before = client.summary()
        with Client(root, state=base / "state") as client:
            if (before != client.summary() or "user 200 (400 tokens)" not in before
                    or len(before.splitlines()) != 9 or len(before) > 1600
                    or "request-191 " in before or "request-199 " not in before
                    or len(client._project.history(201)) != 200):
                raise RuntimeError("Summary or durable history mismatch")
        print("Summary and 200 durable entries verified after reopening")
    finally:
        shutil.rmtree(base)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    retrieval(args.cache)
    local()
