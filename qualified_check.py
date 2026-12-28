"""Check class-qualified lookups on pinned wheels. Never import project code."""
import argparse
import ast
import hashlib
from pathlib import Path
import re
import tempfile
import zipfile

from forgepad import Client
from forgepad.core import safe_name


# File, qualified name and optional expected answer for a live Ollama question.
PROJECTS = {
    "django": ("4.2.23", "dafbfaf52c2f289bd65f4ab935791cb4fb9a198f2a5ba9faf35d7338a77e9803", [
        ("core/paginator.py", "Paginator.page", "number"),
        ("core/cache/backends/base.py", "BaseCache.get", "key"),
        ("core/mail/message.py", "EmailMessage.send", "fail_silently"),
        ("forms/models.py", "BaseModelForm.save", None),
        ("http/response.py", "HttpResponse.write", None),
        ("views/generic/base.py", "View.dispatch", None),
    ]),
    "sphinx": ("8.2.3", "4405915165f13521d875a8c29c8970800a0141c14cc5416a38feca4ea5d9b9c3", [
        ("application.py", "Sphinx.build", "force_all"),
        ("builders/__init__.py", "Builder.write", "build_docnames"),
        ("domains/python/__init__.py", "PythonDomain.clear_doc", "docname"),
        ("environment/__init__.py", "BuildEnvironment.clear_doc", None),
        ("events.py", "EventManager.emit", None),
        ("search/__init__.py", "IndexBuilder.feed", None),
    ]),
    "sympy": ("1.14.0", "e091cc3e99d2141a0ba2847328f5479b05d94a6635cb96148ccb3f34671bd8f5", [
        ("geometry/point.py", "Point.distance", "other"),
        ("geometry/plane.py", "Plane.distance", "o"),
        ("sets/sets.py", "FiniteSet._contains", "other"),
        ("geometry/ellipse.py", "Circle.intersection", None),
        ("geometry/ellipse.py", "Ellipse.intersection", None),
        ("printing/str.py", "StrPrinter._print_Add", None),
    ]),
}


def check(cache, name, model):
    version, digest, queries = PROJECTS[name]
    wheel = cache / f"{name}-{version}.whl"
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
        raise ValueError("Wheel digest mismatch")
    hits = answers = count = 0
    with tempfile.TemporaryDirectory() as base:
        root = Path(base) / "src"
        with zipfile.ZipFile(wheel) as archive:
            for path in archive.namelist():
                if not path.startswith(name + "/") or not path.endswith(".py"):
                    continue
                if not safe_name(path) or not re.fullmatch(r"(?:[\w.-]+/)+[\w.-]+\.py", path, re.ASCII):
                    raise ValueError("Unexpected source path")
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as out:
                    out.write(archive.read(path))
                count += 1
        print(name, count, "Python files", flush=True)
        with Client(root, state=Path(base)/"state", model=model or "qwen2.5-coder:0.5b") as client:
            for suffix, symbol, expected in queries:
                path = name + "/" + suffix
                cls, method = symbol.split(".")
                tree = ast.parse((root / path).read_bytes())
                node, = [n for c in tree.body if isinstance(c, ast.ClassDef) and c.name == cls
                         for n in c.body if isinstance(n, ast.FunctionDef) and n.name == method]
                location = f"{path}:{node.lineno}"
                question = f"In {symbol}, what is the first parameter after self? Reply with just the identifier."
                text = ""
                try:
                    if expected and model:
                        if node.args.args[1].arg != expected:
                            raise ValueError("Invalid answer key")
                        text, found = client.ask_project(question)
                    else:
                        _, found = client.locate(question if expected else symbol)
                except ValueError as exc:
                    if str(exc) != "No matching clean Python definition":
                        raise
                    found = ""
                hit = found == location
                hits += hit
                correct = hit and text.strip().strip(chr(96)) == expected
                answers += int(correct)
                print(symbol, found, hit, "answer", correct if expected and model else "-", flush=True)
    return hits, answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--model", help="Optional native Ollama model for nine parameter questions")
    parser.add_argument("--project", choices=PROJECTS)
    args = parser.parse_args()
    names = [args.project] if args.project else PROJECTS
    results = [check(args.cache, name, args.model) for name in names]
    print("Exact locations", sum(h for h, _ in results), "/", 6 * len(results))
    if args.model:
        print("Exact answer and source", sum(a for _, a in results), "/", 3 * len(results))
