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
            if isinstance(node, ast.ClassDef):
                definitions.extend(f"{node.name}.{m.name}" for m in node.body
                                   if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)))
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
                    stamp = f"v2:{stat.st_mtime_ns}:{stat.st_size}:{stat.st_ino}"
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


def terms(text):
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return re.findall(r"[^\W_]+", text.casefold())


def keywords(task):
    ignored = set("a an is for the i what how in do or this where which only class function method python".split())
    tokens = set(terms(task)) - ignored
    if 'iterate' in tokens:
        tokens.add('iter')
    return tokens


def relevance(query, identifier):
    parts = terms(identifier)
    overlap = query.intersection(parts)
    if not overlap:
        return 0
    return 24 * len(overlap) - min(15, 4 * (len(parts) - len(overlap)))


def qualified_names(task):
    """Read the final owner and method from dotted paths, including calls."""
    paths = re.findall(r"\b[^\W\d]\w*(?:\.[^\W\d]\w*)+\b", task)
    return {".".join(path.split(".")[-2:]) for path in paths}


def ranked(project, query):
    words = set(re.findall(r"\w+", query.casefold()))
    tokens = keywords(query)
    requested = qualified_names(query)
    results = []
    for name, symbols, imports in refresh(project):
        names = symbols.split(", ") if symbols else []
        matches = requested.intersection(names) if name.endswith(".py") else set()
        names = [s for s in names if "." not in s] if name.endswith(".py") else names
        exact = words.intersection(s.casefold() for s in names)
        best = max((relevance(tokens, s) for s in names), default=0)
        score = (100 if query.casefold().strip() in exact else 0) + best + min(12, sum(
            4 * (word in name.casefold()) + 2 * (word in imports.casefold())
            + 3 * (word in symbols.casefold()) for word in words if len(word) > 1))
        if not {"test", "tests"}.intersection(tokens) and re.search(r"(^|[/_])tests?([/_.]|$)", name):
            score = max(1, score - 16) if score else 0
        if score or matches:
            results.append((not matches, -score, name, symbols, imports))
    return [row[1:] for row in sorted(results)[:10]]


def parameter_names(node):
    args = node.args
    names = [a.arg for a in args.posonlyargs + args.args]
    if args.vararg:
        names.append(args.vararg.arg)
    names.extend(a.arg for a in args.kwonlyargs)
    if args.kwarg:
        names.append(args.kwarg.arg)
    return tuple(names)


def excerpt(project, task, *, signature=False):
    """Locate one Python definition without executing repository code."""
    from .core import clean
    query = keywords(task)
    words = set(re.findall(r"\w+", task.casefold()))
    candidates = []
    results = ranked(project, task)
    requested = qualified_names(task)
    # When a qualified match exists, never substitute an unrelated file if
    # reading that source fails or the credential filter blocks it.
    exact = {path: requested.intersection(symbols.split(", "))
             for _, path, symbols, _ in results if requested and path.endswith(".py")}
    scoped = any(exact.values())
    if signature and not scoped:
        raise ValueError("No matching clean Python definition")
    for rank, (_, path, _, _) in enumerate(results):
        if scoped and not exact.get(path):
            continue
        if not path.endswith(".py"):
            continue
        try:
            source = project.read(path)
        except (ValueError, OSError):
            continue
        if not source or clean(source) != source:
            continue
        try:
            tree = ast.parse(source)
        except (SyntaxError, RecursionError):
            continue
        lines = source.split("\n")
        if scoped:
            for owner in ast.walk(tree):
                if isinstance(owner, ast.ClassDef):
                    for method in owner.body:
                        if (isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                                and f"{owner.name}.{method.name}" in exact[path]):
                            if signature:
                                return method.name, f"{path}:{method.lineno}", parameter_names(method)
                            return method.name, f"{path}:{method.lineno}", "\n".join(
                                lines[method.lineno-1:min(method.end_lineno, method.lineno+34)])[:1600]
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            score = relevance(query, node.name)
            if "_" in node.name and node.name.casefold() in words:
                score += 40
            if score:
                candidates.append((-score + 4 * rank, rank, node.lineno, path, node.end_lineno, node.name, lines))
    if not candidates:
        raise ValueError("No matching clean Python definition")
    _, _, start, path, end, symbol, lines = min(candidates)
    return symbol, f"{path}:{start}", "\n".join(lines[start-1:min(end, start+35)])[:1600]
