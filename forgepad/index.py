"""Small incremental Python symbol and import index."""
from .languages import scan, syntax
import ast
import re


def parse(text):
    try:
        tree = ast.parse(text)
    except (SyntaxError, RecursionError):
        return "", ""
    definitions, imports = [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
            imports.extend(item.name for item in node.names)
    return ", ".join(definitions), ", ".join(imports)


def refresh(project):
    previous = {row[0]: row[1:] for row in project.db.execute(
        "SELECT path,stamp,symbols,imports FROM symbols WHERE project=?", (project.key,))}
    result = []
    with project.db:
        for name in project.files():
            symbols = imports = ""
            if name.endswith(".py") or syntax(name):
                try:
                    stat = project.path(name).stat()
                    stamp = f"{stat.st_mtime_ns}:{stat.st_size}:{stat.st_ino}"
                    cached = previous.pop(name, None)
                    if cached and cached[0] == stamp:
                        _, symbols, imports = cached
                    else:
                        text = project.read(name) or ""
                        symbols, imports = scan(name,text) if syntax(name) else parse(text)
                        project.db.execute("INSERT OR REPLACE INTO symbols VALUES(?,?,?,?,?)",
                                           (project.key, name, stamp, symbols, imports))
                except (ValueError, OSError):
                    continue
            result.append((name, symbols, imports))
        project.db.executemany("DELETE FROM symbols WHERE project=? AND path=?",
                               ((project.key, name) for name in previous))
    return result


def ranked(project, query):
    words = set(re.findall(r"\w+", query.casefold()))
    results = []
    for name, symbols, imports in refresh(project):
        exact = set(symbols.casefold().split(", "))
        score = sum(16 * (word in exact) + 8 * (word in symbols.casefold()) + 4 * (word in name.casefold())
                    + 2 * (word in imports.casefold()) for word in words)
        if score:
            results.append((-score, name, symbols, imports))
    return sorted(results)[:10]
