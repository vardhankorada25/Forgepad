"""Small assertion repairs for native Python function debugging."""
import ast
import json
import re

from .core import clean


def predicate_edit(provider, model, span, task, tried):
    root = span.node
    if (clean(task) != task or re.search(r"\b(?:never|not|avoid|don't|except)\b", task, re.I)
            or any(isinstance(n, (ast.ClassDef, ast.Lambda, ast.AsyncFunctionDef, ast.FunctionDef,
                                  ast.Yield, ast.YieldFrom)) and n is not root for n in ast.walk(root))):
        return None
    rows = span.body.splitlines(keepends=True)

    def select(options, question):
        menu = {}
        for label, changes in options.items():
            result = rows.copy()
            for node, value in changes:
                if node.lineno != node.end_lineno:
                    return None
                index = node.lineno - root.lineno
                line = result[index].encode()
                result[index] = (line[:node.col_offset] + value.encode() + line[node.end_col_offset:]).decode()
            patch = span.merge("".join(result))
            if patch not in tried:
                menu[label] = patch
        if not menu:
            return None
        # A failed first choice does not justify silently choosing a different policy.
        if len(menu) < len(options):
            return None
        if len(menu) == 1:
            return next(iter(menu.values())), 0, "quote membership guard"
        answer, tokens = provider.generate(model, [
            dict(role="system", content="Choose one JSON string from the supplied choices."),
            dict(role="user", content=task + "\n" + question + "\n" + ", ".join(menu))],
            choices=tuple(menu))
        key = json.loads(answer)
        if not isinstance(key, str) or key not in menu:
            raise ValueError("Invalid predicate choice")
        return menu[key], tokens, "model predicate selection"

    if (re.search(r"\bdefaults?\b", task, re.I)
            and re.search(r"\b(?:zero|falsy|falsey|missing|None)\b", task, re.I)):
        params = {a.arg for a in root.args.args + root.args.posonlyargs + root.args.kwonlyargs}
        guards = []
        defaults = set()
        for stmt in root.body:
            if not (isinstance(stmt, ast.If) and not stmt.orelse and len(stmt.body) == 1
                    and isinstance(stmt.test, ast.UnaryOp) and isinstance(stmt.test.op, ast.Not)
                    and isinstance(stmt.test.operand, ast.Name)):
                continue
            name = stmt.test.operand.id
            assign = stmt.body[0]
            if (name in params and isinstance(assign, ast.Assign) and len(assign.targets) == 1
                    and isinstance(assign.targets[0], ast.Name) and assign.targets[0].id == name
                    and isinstance(assign.value, (ast.Name, ast.Constant))):
                defaults.add(ast.dump(assign.value))
                guards.append((stmt.test, name))
        if 1 <= len(guards) <= 4 and len(defaults) == 1:
            return select({key: [(test, name + suffix) for test, name in guards]
                           for key, suffix in (("None", " is None"), ("empty string", " == ''"))},
                          "Which value alone should trigger the default?")

    if re.search(r"\b(?:backticks?|quotes?|quotation marks?)\b", task, re.I):
        symbols = {"backtick": chr(96), "single quote": "'", "double quote": '"'}
        hits = []
        for n in ast.walk(root):
            if not (isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], ast.In)
                    and isinstance(n.left, ast.Subscript) and isinstance(n.comparators[0], ast.Tuple)):
                continue
            group = n.comparators[0]
            if group.elts and all(isinstance(e, ast.Constant) and e.value in symbols.values()
                                  for e in group.elts):
                hits.append(group)
        if len(hits) == 1:
            group = hits[0]
            existing = tuple(e.value for e in group.elts)
            choices = {k: [(group, repr(existing + (v,)))] for k, v in symbols.items() if v not in existing}
            if len(choices) == 1:
                label, = choices
                if not re.search(r"\b" + label + r"s?\b", task, re.I):
                    return None
            if choices:
                return select(choices, "Which missing quote should be accepted?")

    if re.search(r"\b(?:bool|boolean|predicate)\b", task, re.I):
        returns = [n.value for n in ast.walk(root) if isinstance(n, ast.Return)]
        if (returns and all(isinstance(v, ast.Constant) and type(v.value) is bool for v in returns)
                and len({v.value for v in returns}) == 1
                and isinstance(root.body[-1], (ast.If, ast.For, ast.While))
                and not root.body[-1].orelse):
            indent = rows[root.body[-1].lineno - root.lineno][:root.body[-1].col_offset]
            if not indent.isspace():
                return None
            nl = "\r\n" if "\r\n" in span.body else "\n"
            patch = span.merge(span.body.rstrip("\r\n") + nl + indent + "return " + str(not returns[0].value))
            if patch not in tried:
                return patch, 0, "boolean fallthrough guard"
    return None
