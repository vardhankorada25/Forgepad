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
            method = "configuration lookup" if "configuration" in menu else "quote membership guard"
            return next(iter(menu.values())), 0, method
        answer, tokens = provider.generate(model, [
            dict(role="system", content="Choose one JSON string from the supplied choices."),
            dict(role="user", content=task + "\n" + question + "\n" + ", ".join(menu))],
            choices=tuple(menu))
        key = json.loads(answer)
        if not isinstance(key, str) or key not in menu:
            raise ValueError("Invalid predicate choice")
        return menu[key], tokens, "model predicate selection"

    if re.search(r"\b(?:cached|attribute|field)\b", task, re.I) and re.search(r"\bNone\b", task):
        params = {a.arg for a in root.args.args + root.args.posonlyargs + root.args.kwonlyargs}
        # Only change a direct return protected by a matching hasattr check.
        # Keep descriptor evaluation count unchanged and avoid introducing a name collision.
        hits = []
        for stmt in root.body:
            if not (isinstance(stmt, ast.If) and not stmt.orelse and len(stmt.body) == 1
                    and isinstance(stmt.body[0], ast.Return)):
                continue
            ret = stmt.body[0]
            value, test = ret.value, stmt.test
            if not (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)
                    and value.value.id in params and isinstance(test, ast.Call)
                    and isinstance(test.func, ast.Name) and test.func.id == "hasattr"
                    and len(test.args) == 2 and not test.keywords
                    and ast.dump(test.args[0]) == ast.dump(value.value)
                    and isinstance(test.args[1], ast.Constant) and test.args[1].value == value.attr):
                continue
            hits.append(ret)
        if len(hits) == 1 and "_cached_value" not in ast.unparse(root):
            ret = hits[0]
            indent = rows[ret.lineno - root.lineno][:ret.col_offset]
            names = [p for p in params if p != ret.value.value.id
                     and re.search(r"\b" + re.escape(p) + r"\b", task)]
            if len(names) == 1 and indent.isspace() and ret.lineno == ret.end_lineno:
                nl = "\r\n" if "\r\n" in span.body else "\n"
                prefix = "_cached_value = " + ast.unparse(ret.value) + nl + indent + "return "
                return select({
                    "None": [(ret, prefix + "_cached_value if _cached_value is not None else " + names[0])],
                    "all falsy values": [(ret, prefix + "_cached_value or " + names[0])],
                }, "When should the fallback replace the cached value?")

    tail = root.body[-1]
    if isinstance(tail, ast.Return) and isinstance(tail.value, ast.Call):
        call = tail.value
        chain = []
        while (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
               and call.func.attr == "replace" and len(call.args) == 2 and not call.keywords
               and all(isinstance(a, ast.Constant) and isinstance(a.value, str)
                       and len(a.value) == 1 for a in call.args)):
            chain.append(tuple(a.value for a in call.args))
            call = call.func.value
        separators = {"space": " ", "tab": "\t", "hyphen": "-", "dot": ".", "underscore": "_"}
        if (2 <= len(chain) <= 5 and isinstance(call, ast.Name)
                and len({pair[1] for pair in chain}) == 1
                and re.search(r"\b(?:normalize|replace|convert)\b", task, re.I)):
            target = chain[0][1]
            choices = {label: [(tail.value, ast.unparse(tail.value) + f".replace({char!r}, {target!r})")]
                       for label, char in separators.items()
                       if char != target and (char, target) not in chain}
            if len(choices) > 1 and sum(bool(re.search(r"\b" + k + r"s?\b", task, re.I))
                                        for k in choices) == 1:
                return select(choices, "Which additional separator should be normalized?")

    if (len(root.body) == 1 and isinstance(tail, ast.Return)
            and isinstance(tail.value, ast.Constant) and tail.value.value is None
            and re.search(r"\bconfigured\b", task, re.I)):
        refs = re.findall(r"\b([a-z][a-z_0-9]*)\.([A-Z][A-Z_0-9]*)\b", task)
        if len(refs) == 1:
            owner, field = refs[0]
            classes = [node for node in ast.parse(span.prefix).body
                       if isinstance(node, ast.ClassDef) and node.name == owner]
            if (len(classes) == 1 and not any(a.arg == owner for a in ast.walk(root)
                                               if isinstance(a, ast.arg))
                    and any(isinstance(s, ast.Assign) and len(s.targets) == 1
                            and isinstance(s.targets[0], ast.Name) and s.targets[0].id == field
                            for s in classes[0].body)):
                return select({"configuration": [(tail.value, owner + "." + field)]}, "")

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
