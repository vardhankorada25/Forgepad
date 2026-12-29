"""Small assertion repairs for native Python function debugging."""
import ast
import errno
import json
import re

from .core import clean


def sequence_edit(provider, model, span, task, issue):
    """Match an explicit sentinel or scalar conversion to one sequence operation."""
    if (not re.search(r"(?m)^AssertionError:", issue) or clean(task) != task
            or clean(span.body) != span.body or re.search(r"\b(?:never|not|avoid|don't|except)\b", task, re.I)):
        return None
    root = span.node
    nodes = list(ast.walk(root))
    if any(n is not root and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                           ast.ClassDef, ast.Lambda)) for n in nodes):
        return None
    empty = re.search(r"\breturn (False|None|True)\b.*\bempty slice\b", task, re.I)
    scalar = re.search(r"\bconvert integer ([a-z_]\w*) to a one-element (tuple|list)\b", task, re.I)
    if bool(empty) == bool(scalar):
        return None
    rows = span.body.splitlines(keepends=True)
    if empty:
        # Limit the substitution to a fallback branch in a slice-building loop.
        targets = [n.orelse[0] for n in nodes if isinstance(n, ast.If) and len(n.orelse) == 1
                   and isinstance(n.orelse[0], ast.Expr)
                   and re.fullmatch(r"\w+\.append\(slice\(0, 0\)\)", ast.unparse(n.orelse[0]))]
        if len(targets) != 1 or not any(targets[0] in ast.walk(n) for n in root.body
                                        if isinstance(n, ast.For)):
            return None
        stmt = targets[0]
        expected = empty[1].capitalize()
        choices = ("False", "None", "True", "unknown")
        question = "What should be returned?"
    else:
        name, expected = scalar[1], scalar[2].lower()
        args = {a.arg for a in root.args.args + root.args.posonlyargs + root.args.kwonlyargs}
        if (name not in args or args & {"int", "isinstance"}
                or any(isinstance(n, ast.Name) and n.id in {"int", "isinstance"}
                       and not isinstance(n.ctx, ast.Load) for n in nodes)):
            return None
        targets = [n for n in root.body if isinstance(n, ast.Return) and isinstance(n.value, ast.Call)
                   and any(isinstance(k.value, ast.Name) and k.value.id == name
                           for k in n.value.keywords)]
        if len(targets) != 1 or any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                                    and n.func.id == "isinstance" and n.args
                                    and ast.unparse(n.args[0]) == name for n in nodes):
            return None
        stmt = targets[0]
        choices = ("tuple", "list", "set", "unknown")
        question = "Choose the container type."
    pos = stmt.lineno - root.lineno
    row = rows[pos]
    indent = row[:stmt.col_offset]
    if not indent.isspace() or stmt.lineno != stmt.end_lineno or row[stmt.end_col_offset:].strip():
        return None
    answer, tokens = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=task + "\n" + question)], choices=choices)
    if json.loads(answer) != expected:
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined sequence edit", tokens)
    nl = "\r\n" if row.endswith("\r\n") else "\n"
    if empty:
        rows[pos] = f"{indent}return {expected}{nl}"
    else:
        value = f"({name},)" if expected == "tuple" else f"[{name}]"
        step = "\t" if indent.endswith("\t") else "    "
        rows.insert(pos, f"{indent}if isinstance({name}, int):{nl}{indent}{step}{name} = {value}{nl}")
    return span.merge("".join(rows)), tokens, "model sequence edit"


def visited_guard(provider, model, span, task, issue):
    """Guard a yield immediately followed by recording the same value in a set."""
    if (not re.search(r"(?m)^AssertionError:", issue)
            or not re.search(r"\bskip (?:already )?(?:visited|seen)\b", task, re.I)
            or not re.search(r"\byield(?:ing)?\b", task, re.I)
            or re.search(r"\b(?:never|not|avoid|don't|except)\b", task, re.I)
            or clean(task) != task or clean(span.body) != span.body):
        return None
    root = span.node
    nodes = list(ast.walk(root))
    if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef))
           and n is not root for n in nodes):
        return None
    if sum(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in nodes) != 1:
        return None
    for index, loop in enumerate(root.body):
        if not isinstance(loop, (ast.For, ast.While)):
            continue
        for stmt, after in zip(loop.body, loop.body[1:]):
            if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Yield)
                    and isinstance(stmt.value.value, ast.Name) and isinstance(after, ast.Expr)):
                continue
            item = stmt.value.value.id
            call = after.value
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr == "add" and isinstance(call.func.value, ast.Name)
                    and len(call.args) == 1 and isinstance(call.args[0], ast.Name)
                    and call.args[0].id == item and not call.keywords):
                return None
            seen = call.func.value.id
            if (not any(isinstance(n, ast.Assign) and ast.unparse(n) == f"{seen} = set()"
                        for n in root.body[:index])
                    or sum(isinstance(n, ast.Name) and n.id == seen
                           and isinstance(n.ctx, (ast.Store, ast.Del)) for n in nodes) != 1
                    or any(isinstance(n, ast.Compare) and ast.unparse(n) == f"{item} in {seen}"
                           for n in ast.walk(loop))):
                return None
            lines = span.body.splitlines(keepends=True)
            pos = stmt.lineno - root.lineno
            indent = lines[pos][:stmt.col_offset]
            if not indent.isspace() or stmt.lineno == after.lineno:
                return None
            choices = ("continue", "break", "unknown")
            answer, tokens = provider.generate(model, [
                dict(role="system", content="Return one JSON string from the allowed choices."),
                dict(role="user", content=task + "\nWhat should happen on a duplicate?")
            ], choices=choices)
            if json.loads(answer) != "continue":
                from .focus import RejectedFunction
                raise RejectedFunction("Model declined duplicate guard", tokens)
            nl = "\r\n" if lines[pos].endswith("\r\n") else "\n"
            step = "\t" if indent.endswith("\t") else "    "
            lines.insert(pos, f"{indent}if {item} in {seen}:{nl}{indent}{step}continue{nl}")
            return span.merge("".join(lines)), tokens, "model visited guard"
    return None


def text_boundary(provider, model, span, task, issue):
    """Limit a text repair to one unambiguous boundary operation."""
    hint = task.lower()
    if (not re.search(r"(?m)^AssertionError:", issue)
            or clean(task) != task or clean(span.body) != span.body
            or re.search(r"\b(?:not|never|avoid|don't|except)\b", hint)):
        return None
    trim = re.search(r"\b(?:strip|remove|trim) trailing whitespace\b", hint)
    edge = re.search(r"\bonly (?:as a |at the )?(prefix|suffix)\b", hint)
    if bool(trim) == bool(edge):
        return None
    rows = span.body.splitlines(keepends=True)
    candidates = []
    for n in ast.walk(span.node):
        if n is not span.node and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                  ast.Lambda, ast.ClassDef)):
            return None
        if trim and isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice):
            cut = n.slice
            if (cut.step or not cut.upper or ast.unparse(cut.upper) != "-1"
                    or n.lineno != n.end_lineno or "newline" not in hint
                    or not isinstance(n.value, (ast.Name, ast.Subscript))):
                continue
            row = rows[n.lineno - span.node.lineno].encode()
            if row[cut.upper.col_offset:n.end_col_offset] != b"-1]":
                continue
            candidates.append((n, cut.upper.col_offset, b"].rstrip()"))
        if (edge and isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "replace" and isinstance(n.func.value, ast.Name)
                and len(n.args) == 2 and not n.keywords and n.lineno == n.end_lineno
                and all(isinstance(a, ast.Constant) and type(a.value) is str for a in n.args)
                and n.args[0].value and n.args[0].value in task and not n.args[1].value):
            row = rows[n.lineno - span.node.lineno].encode()
            start = n.func.value.end_col_offset
            if not row[start:n.end_col_offset].startswith(b".replace("):
                continue
            arg = row[n.args[0].col_offset:n.args[0].end_col_offset]
            candidates.append((n, start, b".remove" + edge[1].encode() + b"(" + arg + b")"))
    if len(candidates) != 1:
        return None
    node, start, replacement = candidates[0]
    if edge:
        expected = "remove" + edge[1]
        choices = ("removeprefix", "removesuffix", "replace", "unknown")
        question = "Choose the required Python string method."
    else:
        expected = "trailing whitespace"
        choices = ("prefix", "suffix", "trailing whitespace", "unknown")
        question = "What should be removed?"
    answer, tokens = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=task + "\n" + question)], choices=choices)
    if json.loads(answer) != expected:
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined boundary edit", tokens)
    pos = node.lineno - span.node.lineno
    row = rows[pos].encode()
    rows[pos] = (row[:start] + replacement + row[node.end_col_offset:]).decode()
    return span.merge("".join(rows)), tokens, "model text boundary"


def missing_edit(provider, model, span, task, issue):
    """Only insert a guard if both the failure and requested fallback are clear."""
    hint = task.lower()
    if (clean(task) != task or clean(span.body) != span.body
            or re.search(r"\b(?:never|not|don't|except|avoid)\b", hint)):
        return None
    root = span.node
    rows = span.body.splitlines(keepends=True)
    nl = "\r\n" if "\r\n" in span.body else "\n"
    if (re.search(r"(?m)^IndexError: list index out of range$", issue)
            and "return an empty string" in hint and re.search(r"\b(?:no|zero|empty)\b", hint)):
        options = []
        for i, stmt in enumerate(root.body):
            if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Subscript)):
                continue
            sub = stmt.targets[0]
            if not (isinstance(sub.value, ast.Name) and ast.unparse(sub.slice) in ("-1", "0")
                    and ast.unparse(sub) in issue):
                continue
            name = sub.value.id
            writes = [n for prev in root.body[:i] for n in ast.walk(prev)
                      if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store)]
            if len(writes) == 1 and any(isinstance(prev, ast.Assign) and prev.targets == writes
                    and isinstance(prev.value, ast.Subscript) and isinstance(prev.value.slice, ast.Slice)
                    for prev in root.body[:i]):
                options.append((stmt, name))
        if len(options) != 1:
            return None
        stmt, name = options[0]
        condition, fallback = f"not {name}", "''"
        choices = ("string", "list", "unknown")
        question = "The slice is empty. What type should be returned?"
    elif (re.search(r"(?m)^ValueError: [^\n]*\bNone$", issue)
          and re.search(r"\breturn false (?:for|on|when given) none\b", hint)):
        args = root.args
        if (len(args.args + args.posonlyargs) != 1 or args.vararg or args.kwarg
                or args.kwonlyargs or not any(isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call)
                and isinstance(n.exc.func, ast.Name) and n.exc.func.id == "ValueError"
                for n in ast.walk(root))):
            return None
        name = (args.posonlyargs + args.args)[0].arg
        stmt = root.body[1 if ast.get_docstring(root) is not None else 0]
        condition, fallback = f"{name} is None", "False"
        choices = ("False", "True", "unknown")
        question = "Which Boolean should be returned specifically for None?"
    else:
        return None
    pos = stmt.lineno - root.lineno
    indent = rows[pos][:stmt.col_offset]
    if not pos or not indent.isspace() or getattr(stmt, "decorator_list", None):
        return None
    answer, tokens = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=task + "\n" + question)], choices=choices)
    if json.loads(answer) != choices[0]:
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined missing input guard", tokens)
    rows.insert(pos, f"{indent}if {condition}:{nl}{indent}{indent}return {fallback}{nl}")
    return span.merge("".join(rows)), tokens, "model missing input guard"


def case_edit(provider, model, span, task, issue):
    """Normalize a unique string comparison while retaining the original value."""
    hint = task.lower()
    if (not re.search(r"\b(?:case[- ]insensitive(?:ly)?|ignore case|ignoring case)\b", hint)
            or re.search(r"\b(?:not|never|avoid|don't|except|case[- ]sensitive)\b", hint)
            or not re.search(r"(?m)^AssertionError:", issue)
            or clean(task) != task or clean(span.body) != span.body):
        return None
    root = span.node
    matches = []
    for node in ast.walk(root):
        if node is not root and isinstance(node, (ast.Lambda, ast.ClassDef, ast.FunctionDef,
                                                 ast.AsyncFunctionDef)):
            return None
        if (isinstance(node, ast.Compare) and len(node.ops) == 1
                and isinstance(node.ops[0], (ast.Eq, ast.NotEq, ast.In, ast.NotIn))):
            left, right = node.left, node.comparators[0]
            if isinstance(left, ast.Constant) and isinstance(right, ast.Name):
                left, right = right, left
            elif isinstance(node.ops[0], (ast.In, ast.NotIn)) and isinstance(
                    right, (ast.Tuple, ast.List, ast.Set)):
                right = right.elts
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr in ("startswith", "endswith") and len(node.args) == 1
              and not node.keywords):
            left, right = node.func.value, node.args[0]
            if isinstance(right, ast.Tuple):
                right = right.elts
        else:
            continue
        literals = right if isinstance(right, list) else [right]
        if (isinstance(left, ast.Name) and literals
                and all(isinstance(x, ast.Constant) and isinstance(x.value, str)
                        and x.value.isascii() for x in literals)
                and (all(x.value.islower() for x in literals) or all(x.value.isupper() for x in literals))):
            matches.append((left, literals[0].value.isupper()))
    if len(matches) != 1:
        return None
    name, upper = matches[0]
    rows = span.body.splitlines(keepends=True)
    index = name.lineno - root.lineno
    row = rows[index].encode()
    at = name.end_col_offset
    # Preserve the input for other uses, including returned strings.
    rows[index] = (row[:at] + (b".upper()" if upper else b".lower()") + row[at:]).decode()
    answer, tokens = provider.generate(model, [
        dict(role="system", content="Select the comparison mode as one JSON string."),
        dict(role="user", content=task + "\nShould we ignore case? Answer yes, no, or unknown.")],
        choices=("yes", "no", "unknown"))
    if json.loads(answer) != "yes":
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined case normalization", tokens)
    return span.merge("".join(rows)), tokens, "model case normalization"


def collection_guard(provider, model, span, task, issue):
    """Guard a failing pop or length check only if the traceback singles it out."""
    hint = task.lower()
    if clean(task) != task or re.search(r"\b(?:not|never|avoid|don't|without)\b", hint):
        return None
    root = span.node
    rows = span.body.splitlines(keepends=True)
    nl = "\r\n" if "\r\n" in span.body else "\n"
    if ("IndexError: pop from empty list" in issue and "return an empty dictionary" in hint
            and re.search(r"\b(?:no|zero)\b", hint)):
        matches = []
        for index, stmt in enumerate(root.body):
            if not (isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call)
                    and not stmt.value.args and not stmt.value.keywords
                    and isinstance(stmt.value.func, ast.Attribute) and stmt.value.func.attr == "pop"
                    and isinstance(stmt.value.func.value, ast.Name)):
                continue
            name = stmt.value.func.value.id
            if (not index or f"{name}.pop()" not in issue or stmt.lineno == root.lineno
                    or not any(isinstance(s, ast.Assign) and len(s.targets) == 1
                               and ast.unparse(s.targets[0]) == name for s in root.body[:index])):
                continue
            matches.append((stmt, name))
        if len(matches) != 1:
            return None
        stmt, name = matches[0]
        pos = stmt.lineno - root.lineno
        indent = rows[pos][:stmt.col_offset]
        if not indent.isspace():
            return None
        rows.insert(pos, f"{indent}if not {name}:{nl}{indent}{indent}return {{}}{nl}")
        prompt = task + "\nThe list is empty before pop(). Which return type is requested?"
        choices = ("dict", "list", "unknown")
    elif ("TypeError: object of type 'int' has no len()" in issue and "integer" in hint
          and re.search(r"\b(?:include|cache|allow|accept) integer keys\b", hint)
          and re.search(r"\bsingle[- ]character\b", hint)):
        matches = []
        for node in ast.walk(root):
            if not isinstance(node, ast.If) or node.lineno != node.test.end_lineno:
                continue
            match = re.fullmatch(r"len\(([a-zA-Z_]\w*)\) == 1", ast.unparse(node.test))
            if match and match[0] in issue:
                matches.append((node, match[1]))
        if len(matches) != 1:
            return None
        node, name = matches[0]
        if (name in {"int", "isinstance"} or any(
                isinstance(n, ast.arg) and n.arg in {"int", "isinstance"}
                or isinstance(n, ast.Name) and n.id in {"int", "isinstance"}
                and isinstance(n.ctx, ast.Store) for n in ast.walk(root))):
            return None
        pos = node.lineno - root.lineno
        row = rows[pos].encode()
        offset = node.test.col_offset
        rows[pos] = (row[:offset] + f"isinstance({name}, int) or ".encode() + row[offset:]).decode()
        prompt = task + "\nWhich type of keys should also be cached?"
        choices = ("integer", "float", "unknown")
    else:
        return None
    answer, cost = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=prompt)], choices=choices)
    if json.loads(answer) != choices[0]:
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined collection guard", cost)
    return span.merge("".join(rows)), cost, "model collection guard"


def regex_edit(provider, model, span, task, issue):
    """Offer a bounded edit to one literal regular expression on assertion evidence."""
    hint = task.lower()
    if not re.search(r"\b(?:newlines?|line breaks?|preceded)\b", hint):
        return None
    if (clean(task) != task or clean(span.body) != span.body
            or re.search(r"\b(?:not|never|avoid|don't|without)\b", hint)
            or not re.search(r"(?m)^AssertionError:", issue)):
        return None
    root = span.node
    module = ast.parse(span.prefix + span.body + span.suffix)
    if not any(isinstance(node, ast.Import) and any(
            alias.name == "re" and not alias.asname for alias in node.names)
            for node in module.body):
        return None
    nodes = list(ast.walk(root))
    if any(isinstance(n, (ast.Lambda, ast.ClassDef, ast.Import, ast.ImportFrom))
           or (n is not root and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
           or (isinstance(n, ast.arg) and n.arg == "re")
           or (isinstance(n, ast.Name) and n.id == "re" and isinstance(n.ctx, ast.Store))
           for n in nodes):
        return None
    calls = [n for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "re"
             and n.func.attr in {"match", "search", "fullmatch", "findall", "finditer", "compile"}]
    if len(calls) != 1:
        return None
    call = calls[0]
    if (call.keywords or len(call.args) != (1 if call.func.attr == "compile" else 2)
            or call.lineno != call.end_lineno or not isinstance(call.args[0], ast.Constant)
            or not isinstance(call.args[0].value, str)):
        return None
    pattern = call.args[0].value
    rows = span.body.splitlines(keepends=True)
    i = call.lineno - root.lineno
    row = rows[i].encode()
    if (re.search(r"\b(?:newlines?|line breaks?)\b", hint)
            and re.search(r"\b(?:including|preserve|keep|across)\b", hint)
            and re.search(r"(?<!\\)\.[*+]", pattern) and "\\n" in issue):
        if row[call.args[-1].end_col_offset:call.end_col_offset].strip() != b")":
            return None
        start = end = call.end_col_offset - 1
        edit = b", re.DOTALL"
        label = "DOTALL"
        reason = "DOTALL lets a wildcard consume newline characters."
    elif (call.func.attr == "search" and "start" in hint and "preceded" in hint
          and "backslash" in hint and "underscore" in hint
          and re.search(r"(?m)^AssertionError: False is not true$", issue)
          and re.fullmatch(r"\[\^\\\\\]\[[a-zA-Z0-9]+\]", pattern)):
        start, end = call.args[0].col_offset, call.args[0].end_col_offset
        edit = ('r"' + r"(?<![_\\])" + pattern[5:] + '"').encode()
        label = "before"
    else:
        return None
    rows[i] = (row[:start] + edit + row[end:]).decode()
    if label == "before":
        prompt = (task + "\nWhere are the excluded characters relative to the match? "
                  "Return before, after, or unknown.")
        choices = ("before", "after", "unknown")
    else:
        prompt = (task + "\nOriginal: " + row.decode().strip() + "\n" + reason
                  + "\nProposed: " + rows[i].strip()
                  + "\nChoose " + label + " if the edit satisfies the request, otherwise abstain.")
        choices = (label, "abstain")
    answer, tokens = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=prompt)], choices=choices)
    if json.loads(answer) != label:
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined regex edit", tokens)
    return span.merge("".join(rows)), tokens, "model regex edit"



def reverse_scan(body, task, issue, lines, start, nl):
    """Keep the first match when a reverse search overwrites its accumulator."""
    if (not re.search(r"\b(?:nearest|most recent|closest)\b", task, re.I)
            or not re.search(r"\breverse\b", task, re.I)
            or not re.search(r"(?m)^AssertionError: (True is not false|False is not true)$", issue)
            or len(body) < 3):
        return None
    init, loop, result = body[-3:]
    if not (isinstance(init, ast.Assign) and len(init.targets) == 1
            and isinstance(init.targets[0], ast.Name) and isinstance(init.value, ast.Constant)
            and init.value.value is None and isinstance(loop, ast.For) and not loop.orelse
            and isinstance(result, ast.Return)):
        return None
    name = init.targets[0].id
    if not any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(result)):
        return None
    iterator, item = loop.iter, loop.target
    if isinstance(iterator, ast.Call) and ast.unparse(iterator.func) == "enumerate":
        if len(iterator.args) != 1 or not isinstance(item, ast.Tuple) or len(item.elts) != 2:
            return None
        iterator, item = iterator.args[0], item.elts[1]
    if not (isinstance(iterator, ast.Call) and ast.unparse(iterator.func) == "reversed"
            and isinstance(item, ast.Name) and item.id != name):
        return None
    match = loop.body[-1]
    if not (isinstance(match, ast.If) and not match.orelse and len(match.body) == 1):
        return None
    put = match.body[0]
    if (not isinstance(put, ast.Assign) or len(put.targets) != 1
            or ast.unparse(put.targets[0]) != name or ast.unparse(put.value) != item.id
            or put.lineno == match.lineno or put.lineno != put.end_lineno
            or sum(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                   and n.id == name for n in ast.walk(loop)) != 1):
        return None
    pos = put.lineno - start
    indent = lines[pos][:put.col_offset]
    if not indent.isspace() or lines[pos][put.end_col_offset:].strip():
        return None
    lines.insert(pos + 1, indent + "break" + nl)
    return "stop after first match"


def full_parse(span, body, task, issue, lines, start, nl):
    """Reuse a sibling parser's end check on a single-use tokenizer."""
    if (not re.search(r"\breject trailing (?:input|tokens|text)\b", task, re.I)
            or not re.search(r"(?m)^AssertionError: \w+ not raised\b", issue)
            or len(body) != 1 or not isinstance(body[0], ast.Return)):
        return None
    ret = body[0]
    call = ret.value
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
            and len(call.args) == 1 and not call.keywords and isinstance(call.args[0], ast.Call)
            and ast.unparse(call.args[0].func) == "Tokenizer"
            and ret.lineno == ret.end_lineno and ret.lineno > start):
        return None
    if any((isinstance(n, ast.Name) and n.id in {"stream", "parsed"})
           or (isinstance(n, ast.arg) and n.arg in {"stream", "parsed"})
           for n in ast.walk(span.node)):
        return None
    module = ast.parse(span.prefix + span.body + span.suffix)
    if not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr == "expect" and len(n.args) == 1
               and isinstance(n.args[0], ast.Constant) and n.args[0].value == "END"
               and any(k.arg == "expected" for k in n.keywords) for n in ast.walk(module)):
        return None
    pos = ret.lineno - start
    indent = lines[pos][:ret.col_offset]
    if not indent.isspace() or lines[pos][ret.end_col_offset:].strip():
        return None
    statements = ("stream = " + ast.unparse(call.args[0]), f"parsed = {call.func.id}(stream)",
                  'stream.expect("END", expected="end of expression")', "return parsed")
    lines[pos] = nl.join(indent + s for s in statements) + nl
    return "check end after parsing"


def boundary_edit(provider, model, span, task, issue):
    if clean(task) != task or re.search(r"\b(?:never|avoid|don't|do not|not reject|not use)\b", task, re.I):
        return None
    node = span.node
    body = node.body[1:] if ast.get_docstring(node) is not None else node.body
    lines = span.body.splitlines(keepends=True)
    nl = "\r\n" if "\r\n" in span.body else "\n"
    args = body, task, issue, lines, node.lineno, nl
    label = reverse_scan(*args) or full_parse(span, *args)
    if not label:
        return None
    candidate = "".join(lines)
    error = re.search(r"(?m)^AssertionError: .{1,150}$", issue)
    if not error or clean(error[0]) != error[0] or clean(candidate) != candidate:
        return None
    if label == "check end after parsing":
        label = "fix"
        evidence = "The module already uses expect('END', expected=...) to reject leftover input."
        prompt = (task + "\n" + error[0] + "\n" + evidence + "\nOriginal:\n" + span.body
                  + "\nProposed:\n" + candidate + "\nDoes this fix the reported failure? Choose fix or abstain.")
        system = "Review a Python patch. Return one JSON string."
    else:
        prompt = (task + "\nProposed fix:\n" + candidate
                  + "\nChoose " + label + " if the code satisfies the request, otherwise abstain.")
        system = "Return one JSON string from the allowed choices."
    answer, tokens = provider.generate(model, [
        dict(role="system", content=system),
        dict(role="user", content=prompt)], choices=(label, "abstain"))
    if json.loads(answer) != label:
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined boundary edit", tokens)
    return span.merge(candidate), tokens, "model boundary edit"


def input_guard(provider, model, span, task, issue, tried):
    """Select a small input normalization or rejection from traceback evidence."""
    if tried or clean(task) != task or re.search(r"\b(?:never|not|avoid|don't|except)\b", task, re.I):
        return None
    root = span.node
    match = re.findall(r"(?m)^AttributeError: '(\w+)' object has no attribute '(\w+)'", issue)
    if len(match) != 1 or not re.search(r"\bin " + re.escape(root.name) + r"\s*$", issue, re.M):
        return None
    kind, attr = match[0]
    args = {a.arg for a in root.args.args + root.args.posonlyargs + root.args.kwonlyargs}
    nodes = list(ast.walk(root))
    hits = [n for n in nodes if isinstance(n, ast.Attribute) and n.attr == attr
            and isinstance(n.value, ast.Name) and n.value.id in args]
    if len(hits) != 1:
        return None
    name = hits[0].value.id
    blocked = {"str", "isinstance", "ValueError"}
    if (args & blocked or any(isinstance(n, (ast.Lambda, ast.ClassDef, ast.Import, ast.ImportFrom))
            or (n is not root and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
            or (isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in blocked)
            for n in nodes)):
        return None
    body = root.body[1:] if ast.get_docstring(root) is not None else root.body
    if not body or body[0].lineno == root.lineno:
        return None
    lines = span.body.splitlines(keepends=True)
    pos = body[0].lineno - root.lineno
    indent = lines[pos][:body[0].col_offset]
    if not indent.isspace():
        return None
    if (kind == "NoneType" and re.search(r"\braise ValueError\b", task, re.I)
            and re.search(r"\bmissing\b", task, re.I) and re.search(r"\bempty\b", task, re.I)
            and re.search(r"\b" + re.escape(name) + r"\b", task)
            and isinstance(body[0], (ast.Return, ast.Assign, ast.Expr))
            and isinstance(body[0].value, ast.Call) and body[0].value.func is hits[0]):
        condition = f"not {name}"
        action = f"raise ValueError('empty {name}')"
        label = "reject missing and empty"
    elif (attr in {"split", "strip", "startswith", "endswith", "lower", "upper"}
          and re.search(r"\baccept " + re.escape(kind) + r" instances\b", task, re.I)
          and re.search(r"\btext\b", task, re.I) and kind[0].isupper()):
        # Reuse only an existing qualified constructor. Preserve every later check.
        calls = [n for n in ast.walk(body[0]) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute) and n.func.attr == kind
                 and isinstance(n.func.value, ast.Name) and n.func.value.id not in args
                 and not n.keywords and len(n.args) == 1 and isinstance(n.args[0], ast.Name)
                 and n.args[0].id == name]
        if len(calls) != 1 or any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                                  and n.id == name for n in nodes):
            return None
        condition = f"isinstance({name}, {ast.unparse(calls[0].func)})"
        action = f"{name} = str({name})"
        label = "normalize instance to text"
    else:
        return None
    nl = "\r\n" if "\r\n" in span.body else "\n"
    candidate = indent + "if " + condition + ":" + nl + indent * 2 + action + nl
    prompt = (task + "\nFailure: " + kind + " lacks " + attr + " on argument " + name
              + "\nProposed edit before the existing logic:\n" + candidate
              + "Choose " + label + " if the edit addresses the failure, otherwise abstain.")
    answer, tokens = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=prompt)], choices=(label, "abstain"))
    selection = json.loads(answer)
    if selection == "abstain":
        from .focus import RejectedFunction
        raise RejectedFunction("Model declined input guard", tokens)
    if selection != label:
        raise ValueError("Invalid input guard choice")
    lines.insert(pos, candidate)
    return span.merge("".join(lines)), tokens, "model input guard"


def versioned_path(root, task):
    """Move versioning past a path override only for a straight-line fallback."""
    if not (re.search(r"\bversion\b", task, re.I)
            and re.search(r"\bsubdirector(?:y|ies)\b", task, re.I)
            and re.search(r"\bboth\b", task, re.I)):
        return None
    body = root.body[1:] if ast.get_docstring(root) is not None else root.body
    if len(body) != 3:
        return None
    base, path, tail = body
    for stmt in (base, path):
        if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name) and isinstance(stmt.value, ast.Call)):
            return None
    factory, wrap = base.value, path.value
    if not (len(factory.keywords) == 1 and factory.keywords[0].arg == "version"
            and isinstance(factory.keywords[0].value, ast.Name)
            and isinstance(wrap.func, ast.Name) and wrap.func.id == "Path"
            and len(wrap.args) == 1 and not wrap.keywords
            and isinstance(tail, ast.Return) and isinstance(tail.value, ast.Name)
            and tail.value.id == path.targets[0].id):
        return None
    lookup = wrap.args[0]
    if not (isinstance(lookup, ast.Call) and isinstance(lookup.func, ast.Attribute)
            and lookup.func.attr == "get" and len(lookup.args) == 2 and not lookup.keywords
            and isinstance(lookup.args[1], ast.Name) and lookup.args[1].id == base.targets[0].id):
        return None
    version = factory.keywords[0].value.id
    if (version in (base.targets[0].id, path.targets[0].id)
            or not re.search(r"\b" + re.escape(version) + r"\b", task)
            or sum(isinstance(n, ast.Name) and n.id == version for n in ast.walk(root)) != 1):
        return None
    unversioned = ast.Call(func=factory.func, args=factory.args, keywords=[])
    return [(factory, ast.unparse(unversioned)), (tail.value, f"{tail.value.id} / {version}")]


def trailing_pair(span, task, issue, tried):
    """Only duplicate a single final delimiter when the assertion shows exactly that change."""
    hints = re.findall(r"\bdouble a single trailing (backslash|slash|colon)\b", task.lower())
    if (len(hints) != 1 or clean(task) != task or issue.count("AssertionError:") != 1
            or re.search(r"\b(?:never|not|avoid|don't|except)\b", task, re.I)):
        return None
    char = {"backslash": "\\", "slash": "/", "colon": ":"}[hints[0]]
    match = re.search(r"(?m)^AssertionError: ('[^'\n]{1,128}') != ('[^'\n]{1,128}')$", issue)
    if not match:
        return None
    try:
        actual, expected = map(ast.literal_eval, match.groups())
    except (SyntaxError, ValueError):
        return None
    if (not actual.endswith(char) or actual.endswith(char * 2) or expected != actual + char):
        return None
    root = span.node
    tail = root.body[-1]
    if (not isinstance(root.returns, ast.Name) or root.returns.id != "str"
            or not isinstance(tail, ast.Return) or not isinstance(tail.value, ast.Name)
            or tail.lineno != tail.end_lineno):
        return None
    name = tail.value.id
    if not any(a.arg == name and isinstance(a.annotation, ast.Name) and a.annotation.id == "str"
               for a in root.args.args + root.args.posonlyargs):
        return None
    rows = span.body.splitlines(keepends=True)
    index = tail.lineno - root.lineno
    if rows[index].strip() != f"return {name}":
        return None
    expr = (f"{name} + {char!r} if {name}.endswith({char!r}) "
            f"and not {name}.endswith({char * 2!r}) else {name}")
    rows[index] = rows[index].replace("return " + name, "return " + expr)
    patch = span.merge("".join(rows))
    if patch not in tried:
        return patch, 0, "single trailing delimiter"


def errno_guard(span, task, issue, tried):
    """Extend one explicit errno comparison when the failing call names the new code."""
    pairs = re.findall(r"\b(?:Treat|Handle) (E[A-Z0-9]+) like (E[A-Z0-9]+)\b", task)
    if (len(pairs) != 1 or clean(task) != task
            or re.search(r"\b(?:never|not|avoid|don't|except)\b", task, re.I)
            or len(re.findall(r"(?m)^OSError: \[Errno \d+\]", issue)) != 1):
        return None
    new, old = pairs[0]
    if (new == old or not isinstance(getattr(errno, new, None), int)
            or set(re.findall(r"\bE[A-Z0-9]+\b", task)) != {new, old}
            or not re.search(r"\berrno\." + new + r"\b", issue)):
        return None
    hits = []
    for stmt in span.node.body:
        if not isinstance(stmt, ast.Try):
            continue
        for handler in stmt.handlers:
            if (not isinstance(handler.type, ast.Name) or handler.type.id != "OSError"
                    or not handler.name or len(handler.body) != 2):
                continue
            guard, tail = handler.body
            if (isinstance(guard, ast.If) and not guard.orelse and len(guard.body) == 1
                    and isinstance(guard.body[0], ast.Return)
                    and isinstance(tail, ast.Raise) and tail.exc is None
                    and ast.unparse(guard.test) == f"{handler.name}.errno == errno.{old}"):
                hits.append((guard.test, handler.name))
    if len(hits) != 1:
        return None
    node, name = hits[0]
    if node.lineno != node.end_lineno:
        return None
    rows = span.body.splitlines(keepends=True)
    index = node.lineno - span.node.lineno
    line = rows[index].encode()
    expr = f"{name}.errno in (errno.{old}, errno.{new})"
    rows[index] = (line[:node.col_offset] + expr.encode() + line[node.end_col_offset:]).decode()
    patch = span.merge("".join(rows))
    if patch not in tried:
        return patch, 0, "OS error guard"


def attribute_options(root, task):
    """Extend a final class attribute fallback without changing earlier return paths."""
    if not (re.search(r"\b(?:instance|object)\b", task, re.I)
            and re.search(r"\b(?:missing|absent|empty)\b", task, re.I)):
        return None
    tail = root.body[-1]
    if not isinstance(tail, ast.Return) or not isinstance(tail.value, ast.Attribute):
        return None
    attr = tail.value
    owner = attr.value
    params = {a.arg for a in root.args.args + root.args.posonlyargs + root.args.kwonlyargs}
    if (not isinstance(owner, ast.Attribute) or owner.attr != "__class__"
            or not isinstance(owner.value, ast.Name) or owner.value.id not in params
            or "getattr" in params or attr.attr not in ("__name__", "__qualname__", "__module__")
            or not re.search(r"\b" + attr.attr + r"\b", task)
            or any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                   and n.id in (owner.value.id, "getattr") for n in ast.walk(root))):
        return None
    fallback = ast.unparse(attr)
    lookup = f"getattr({owner.value.id}, {attr.attr!r}, {fallback})"
    return {"missing": [(attr, lookup)], "empty": [(attr, f"{lookup} or {fallback}")]}


def qualified_key(root, task, issue):
    """Preserve qualified keys only when the failing diff shows a duplicated scheme."""
    if not all(re.search(pattern, task, re.I) for pattern in (
            r"\b(?:preserve|keep)\b", r"\bscheme\b", r"\bkeys?\b", r"\bwildcard\b")):
        return None
    hits = []
    for node in ast.walk(root):
        if not (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store)
                and isinstance(node.value, ast.Name) and isinstance(node.slice, ast.JoinedStr)
                and len(node.slice.values) == 2):
            continue
        prefix, field = node.slice.values
        if not (isinstance(prefix, ast.Constant) and isinstance(prefix.value, str)
                and re.fullmatch(r"[a-z]+://\*", prefix.value)
                and isinstance(field, ast.FormattedValue) and field.conversion == -1
                and field.format_spec is None and isinstance(field.value, ast.Name)):
            continue
        # The assertion supplies evidence only. Never insert its text into source.
        pattern = (r"(?m)^AssertionError: \{'" + re.escape(prefix.value)
                   + r"([a-z]+://[^'\s]+)': None\} != \{'\1': None\}$")
        if re.search(pattern, issue):
            name = field.value.id
            hits.append((node.slice, f"{name} if '://' in {name} else {ast.unparse(node.slice)}"))
    return hits if len(hits) == 1 else None


def predicate_edit(provider, model, span, task, tried, *, failed_type=None, issue=""):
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
            for node, value in sorted(changes, key=lambda pair: pair[0].col_offset, reverse=True):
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
        if len(menu) == 1 and "version" in menu:
            return menu["version"], 0, "versioned path fallback"
        if len(menu) == 1:
            method = {"configuration": "configuration lookup", "container": "container type guard",
                      "url": "URL encoding", "qualified": "qualified key guard"}.get(
                next(iter(menu)), "quote membership guard")
            return next(iter(menu.values())), 0, method
        answer, tokens = provider.generate(model, [
            dict(role="system", content="Choose one JSON string from the supplied choices."),
            dict(role="user", content=task + "\n" + question + "\n" + ", ".join(menu))],
            choices=tuple(menu))
        key = json.loads(answer)
        if not isinstance(key, str) or key not in menu:
            raise ValueError("Invalid predicate choice")
        if key == "abstain":
            from .focus import RejectedFunction
            raise RejectedFunction("Model declined scoped repair", tokens)
        return menu[key], tokens, "model predicate selection"

    # A comment-bearing prefix or suffix can make a structural match invalid.
    # Keep the original predicate and let the model choose the blank policy.
    if ("AssertionError: True is not false" in issue
            and re.search(r"\bexclude\b", task, re.I)
            and re.search(r"\bcomments?\b", task, re.I)
            and re.search(r"\bwhitespace\b", task, re.I)
            and isinstance(root.body[-1], ast.Return)):
        expr = root.body[-1].value
        if isinstance(expr, ast.BoolOp) and isinstance(expr.op, ast.And):
            first = expr.values[0]
            owners = {n.value.id for n in ast.walk(first) if isinstance(n, ast.Attribute)
                      and isinstance(n.value, ast.Name) and not n.value.id.startswith("_")}
            fields = [(name, field) for name in owners for field in ("prefix", "suffix")
                      if re.search(r"\b" + re.escape(name) + r"[ .]" + field + r"\b", task)]
            if (len(fields) == 1 and first.lineno == first.end_lineno
                    and not any(isinstance(n, ast.Attribute) and n.attr == fields[0][1]
                                for n in ast.walk(expr))):
                owner, field = fields[0]
                attr = owner + "." + field
                raw = rows[first.lineno - root.lineno].encode()[first.col_offset:first.end_col_offset].decode()
                return select({
                    "whitespace allowed": [(first, f"not {attr}.strip() and ({raw})")],
                    "empty only": [(first, f"not {attr} and ({raw})")],
                    "abstain": [],
                }, f"Which values of {attr} may still match the existing predicate?")

    if failed_type:
        # Only broaden the guard when the failing container and the request agree.
        types = {"tuple", "list", "set", "frozenset"}
        params = {arg.arg for arg in root.args.posonlyargs + root.args.args + root.args.kwonlyargs}
        if (failed_type not in types or re.search(r"\b(?:reject|exclude|disallow)\b", task, re.I)
                or not re.search(r"\b" + failed_type + r"s?\b", task, re.I)
                or any(isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
                       and node.id in types | params | {"isinstance"} for node in ast.walk(root))
                or params & (types | {"isinstance"})):
            return None
        hits = []
        for stmt in root.body:
            if not isinstance(stmt, ast.If):
                continue
            call = stmt.test
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                    and call.func.id == "isinstance" and not call.keywords and len(call.args) == 2
                    and isinstance(call.args[0], ast.Name) and call.args[0].id in params
                    and isinstance(call.args[1], ast.Name) and call.args[1].id in types - {failed_type}
                    and re.search(r"\b" + call.args[1].id + r"s?\b", task, re.I)):
                hits.append(call.args[1])
        if len(hits) != 1:
            return None
        original, = hits
        return select({"container": [(original, f"({original.id}, {failed_type})")]}, "")

    if "ValueError: not enough values to unpack" in issue:
        if (not re.search(r"(?m)^ValueError: not enough values to unpack \(expected 2, got 0\)$", issue)
                or not re.search(r"\bempty (?:pairs|input|rows)\b", task, re.I)
                or not re.search(r"\bempty (?:dict|dictionary|mapping)\b", task, re.I)):
            return None
        # Preserve the one-pass conversion and let nonempty malformed rows still fail.
        statements = root.body[1:] if ast.get_docstring(root) is not None else root.body
        if len(statements) != 2:
            return None
        guard, tail = statements
        if (not isinstance(guard, ast.If) or guard.orelse or len(guard.body) != 1
                or not isinstance(guard.body[0], ast.Assign) or len(guard.body[0].targets) != 1):
            return None
        target, call = guard.body[0].targets[0], guard.body[0].value
        if (not isinstance(target, ast.Tuple) or len(target.elts) != 2
                or not all(isinstance(n, ast.Name) for n in target.elts)):
            return None
        left, right = (n.id for n in target.elts)
        if (left == right or not {left, right} <= {a.arg for a in root.args.args}
                or ast.unparse(guard.test) != f"{right} is None"
                or ast.unparse(call) != f"unzip({left})"
                or ast.unparse(tail) != f"return dict(zip({left}, {right}))"):
            return None
        return select({"empty columns": [(call, f"unzip({left}) or ((), ())")], "abstain": []},
                      "No pairs to unpack. Use two empty columns to produce an empty mapping or abstain?")

    tail = root.body[-1]
    if (isinstance(tail, ast.Return) and isinstance(tail.value, ast.Call)
            and re.search(r"\b(?:distinct|unique)\b", task, re.I)
            and not re.search(r"\b(?:sort|sorted|last|reverse)\b", task, re.I)):
        join = tail.value
        if (isinstance(join.func, ast.Attribute) and join.func.attr == "join"
                and isinstance(join.func.value, ast.Constant) and join.func.value.value == ", "
                and len(join.args) == 1 and not join.keywords and isinstance(join.args[0], ast.ListComp)):
            comp = join.args[0]
            gen = comp.generators[0]
            if (len(comp.generators) == 1 and not gen.ifs and not gen.is_async
                    and isinstance(gen.target, ast.Name) and isinstance(gen.iter, ast.Name)
                    and ast.unparse(comp.elt) == f"repr({gen.target.id})"
                    and not any(isinstance(n, (ast.Name, ast.arg)) and
                                getattr(n, "id", getattr(n, "arg", "")) == "dict" for n in ast.walk(root))
                    and re.search(r"""(?m)^AssertionError: (["'])([^\n]{1,128}?), \2\1 != \1\2\1$""", issue)):
                return select({"unique representations": [(comp, f"dict.fromkeys({ast.unparse(comp)})")],
                               "abstain": []},
                              "The same text was repeated. Keep unique representations or abstain?")

    # Retain the type exclusion while removing only the named label filters.
    if (isinstance(tail, ast.Return) and isinstance(tail.value, ast.ListComp)
            and len(tail.value.generators) == 1
            and re.search(r"(?m)^AssertionError: 0 != [1-9]\d*$", issue)
            and re.search(r"\bkeep\b.*\bvisible\b", task, re.I)
            and re.search(r"\bexclude only\b.*\btypes\b", task, re.I)):
        gen = tail.value.generators[0]
        if (not gen.is_async and isinstance(gen.target, ast.Name)
                and isinstance(tail.value.elt, ast.Name) and tail.value.elt.id == gen.target.id
                and len(gen.ifs) == 1 and isinstance(gen.ifs[0], ast.UnaryOp)
                and isinstance(gen.ifs[0].op, ast.Not)):
            expr = gen.ifs[0].operand
            if isinstance(expr, ast.BoolOp) and isinstance(expr.op, ast.Or):
                *labels, check = expr.values
                words = re.sub("[^a-z]", "", task.lower()).replace("sname", "name")
                if (isinstance(check, ast.Call) and isinstance(check.func, ast.Name)
                        and check.func.id == "isinstance" and len(check.args) == 2 and not check.keywords
                        and isinstance(check.args[0], ast.Name) and check.args[0].id == gen.target.id
                        and isinstance(check.args[1], ast.Name)
                        and all(isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name)
                                and a.value.id == gen.target.id and a.attr.lower().endswith("name")
                                and a.attr.lower().replace("_", "").replace("sname", "name") in words
                                for a in labels)):
                    return select({"exclude only types": [(expr, ast.unparse(check))], "abstain": []},
                                  f"Current exclusion: {ast.unparse(expr)}. Expected a visible item but got none. "
                                  "Choose the requested exclusion policy.")

    # Only unwrap a URL encoder when HTML escaping accounts for the entire mismatch.
    if (isinstance(tail, ast.Return) and re.search(r"\bURL\b", task, re.I)
            and re.search(r"\bliteral (?:query separators|ampersands)\b", task, re.I)):
        call = tail.value
        diff = re.findall(r"(?m)^AssertionError: '([^'\n]+)' != '([^'\n]+)'$", issue)
        if (len(diff) == 1 and "&amp;" in diff[0][0]
                and diff[0][0].replace("&amp;", "&") == diff[0][1]
                and isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id == "escape" and not call.keywords and len(call.args) == 1
                and isinstance(call.args[0], ast.Call) and isinstance(call.args[0].func, ast.Name)
                and call.args[0].func.id in {"quote", "quote_plus", "urlencode"}):
            return select({"url": [(call, ast.unparse(call.args[0]))]}, "")

    # Pair exception and absent-result paths only when both echo the same input.
    if (re.search(r"\blookup", task, re.I) and re.search(r"\berrors?\b", task, re.I)
            and re.search(r"\bmissing\b", task, re.I)
            and re.search(r"(?m)^AssertionError: '.+' is not None$", issue)):
        params = {arg.arg for arg in root.args.args + root.args.posonlyargs}
        for attempt, guard in zip(root.body, root.body[1:]):
            if (not isinstance(attempt, ast.Try) or len(attempt.handlers) != 1
                    or attempt.finalbody or attempt.orelse or not isinstance(guard, ast.If)):
                continue
            handler = attempt.handlers[0].body
            if len(handler) != 1 or len(guard.body) != 1:
                continue
            nodes = [handler[0], guard.body[0]]
            if not all(isinstance(n, ast.Return) and isinstance(n.value, ast.Name)
                       and n.value.id in params for n in nodes):
                continue
            name = nodes[0].value.id
            stmt = attempt.body[0]
            if (len(attempt.body) != 1 or not isinstance(stmt, ast.Assign)
                    or len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name)
                    or not isinstance(stmt.value, ast.Call)
                    or not any(isinstance(a, ast.Name) and a.id == name for a in stmt.value.args)
                    or attempt.handlers[0].name == name or nodes[1].value.id != name
                    or any(isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store)
                           for n in ast.walk(root))):
                continue
            test = guard.test
            if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
                test = test.values[0]
            if (isinstance(test, ast.Compare) and len(test.ops) == 1
                    and isinstance(test.left, ast.Name) and test.left.id == stmt.targets[0].id
                    and isinstance(test.ops[0], ast.Is) and isinstance(test.comparators[0], ast.Constant)
                    and test.comparators[0].value is None):
                return select({"None": [(n.value, "None") for n in nodes],
                               "abstain": []},
                              "Return None for both errors and missing results, or abstain if unclear?")

    attributes = attribute_options(root, task)
    if attributes:
        return select(attributes, "Use the fallback only for missing attributes, or also for empty values?")
    keys = qualified_key(root, task, issue)
    if keys:
        return select({"qualified": keys}, "")

    if (len(set(re.findall(r"\b(?:negative|positive)\b", task.lower()))) == 1
            and re.search(r"\bzero\b", task, re.I)
            and not re.search(r"\b(?:reject|raise|exclude)\b", task, re.I)):
        numeric = {a.arg for a in root.args.args + root.args.posonlyargs + root.args.kwonlyargs
                   if isinstance(a.annotation, ast.Name) and a.annotation.id == "int"}
        numeric.difference_update(n.id for n in ast.walk(root)
                                  if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
        guards = [s.test for s in root.body if isinstance(s, ast.If) and not s.orelse
                  and isinstance(s.test, ast.UnaryOp) and isinstance(s.test.op, ast.Not)
                  and isinstance(s.test.operand, ast.Name) and s.test.operand.id in numeric
                  and len(s.body) == 1 and isinstance(s.body[0], ast.Return)
                  and isinstance(s.body[0].value, ast.Constant)]
        if len(guards) == 1:
            guard, = guards
            name = guard.operand.id
            return select({"negative": [(guard, f"{name} <= 0")],
                           "positive": [(guard, f"{name} >= 0")]},
                          f"Zero already triggers the early return. Which other sign of {name} does the request mention?")

    if re.search(r"\bdefault\b", task, re.I) and re.search(r"\bNone\b", task):
        positional = root.args.posonlyargs + root.args.args
        pairs = list(zip(positional[len(positional)-len(root.args.defaults):], root.args.defaults))
        pairs.extend(zip(root.args.kwonlyargs, root.args.kw_defaults))
        hits = []
        for arg, default in pairs:
            if not (isinstance(default, ast.Name) and default.id.isupper()
                    and re.search(r"\b" + re.escape(arg.arg) + r"\b", task)):
                continue
            refs = [n for stmt in root.body for n in ast.walk(stmt)
                    if isinstance(n, ast.Name) and n.id == arg.arg]
            if (len(refs) == 1 and isinstance(refs[0].ctx, ast.Load)
                    and any(isinstance(call, ast.Call) and refs[0] in call.args
                            for stmt in root.body for call in ast.walk(stmt))
                    and not any((isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                                 and n.id == default.id) or (isinstance(n, ast.arg) and n.arg == default.id)
                                for n in ast.walk(root))):
                hits.append((refs[0], default.id))
        if len(hits) == 1:
            ref, fallback = hits[0]
            name = ref.id
            return select({
                "None or empty": [(ref, f"{fallback} if {name} is None or {name} == '' else {name}")],
                "None only": [(ref, f"{fallback} if {name} is None else {name}")],
            }, "Which inputs should use the declared default?")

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

    path_changes = versioned_path(root, task)
    if path_changes:
        return select({"version": path_changes}, "")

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


def protocol_edit(provider, model, span, task, issue):
    """Require a unique AST site and local model agreement on the Python protocol."""
    from .focus import RejectedFunction
    root = span.node
    if (clean(task) != task or clean(span.body) != span.body
            or re.search(r"\b(?:never|not|avoid(?! frame offsets\b)|don't|except|without)\b", task, re.I)
            or any(n is not root and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                    ast.ClassDef, ast.Lambda)) for n in ast.walk(root))):
        return None
    args = {a.arg for a in root.args.posonlyargs + root.args.args + root.args.kwonlyargs}
    rows = span.body.splitlines(keepends=True)
    edits = []
    assertion = re.search(r"(?m)^AssertionError:", issue)
    for n in ast.walk(root):
        if not isinstance(n, (ast.If, ast.Assign, ast.Call, ast.Return)):
            continue
        i = n.lineno - root.lineno
        row = rows[i]
        if (isinstance(n, ast.Call) and assertion and "key" in task.lower()
                and "string" in task.lower() and "type" in task.lower()):
            if n.lineno != n.end_lineno:
                continue
            expr = row.encode()[n.col_offset:n.end_col_offset].decode()
            m = re.fullmatch(r"all\((\w+) is str for (\w+) in (\w+)\.keys\(\)\)", expr)
            if not m:
                continue
            typ, key, obj = m.groups()
            binding = f"{typ} = type({obj})"
            if (obj in args and len({typ, key, obj}) == 3
                    and sum(isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)
                            and x.id == typ for x in ast.walk(root)) == 1
                    and any(isinstance(x, ast.Assign) and x.lineno < n.lineno
                            and ast.unparse(x) == binding for x in root.body)):
                start = n.col_offset + len("all(")
                data = row.encode()
                replacement = data[:start] + f"type({key})".encode() + data[start+len(typ.encode()):]
                edits.append((i, replacement.decode(), (f"type({key})", f"type({obj})", "unknown"),
                              f"Choose the Python expression for the type of {key}."))
        elif (isinstance(n, ast.If) and "has_key" in task and "keys" in task.lower()
              and re.search(r"(?m)^AttributeError: .*has_key", issue)):
            m = re.fullmatch(r"if not (\w+)\.has_key\((\w+)\):", row.strip())
            if m and set(m.groups()) <= args and n in root.body:
                obj, key = m.groups()
                edits.append((i, row.replace(f"not {obj}.has_key({key})", f"{key} not in {obj}.keys()"),
                              ("keys", "values", "unknown"), "Which mapping method lists column names?"))
        elif (isinstance(n, ast.Return) and assertion and n in root.body
              and "getgeneratorstate" in task and "newly created" in task.lower()
              and any(isinstance(stmt, ast.Import) and any(a.name == "inspect" and not a.asname
                      for a in stmt.names) for stmt in ast.parse(span.prefix).body)):
            m = re.fullmatch(r"return (\w+)\.gi_frame and \1\.gi_frame\.f_lasti == -1", row.strip())
            if m and m[1] in args:
                code = f"return inspect.getgeneratorstate({m[1]}) == inspect.GEN_CREATED"
                edits.append((i, row.replace(row.strip(), code),
                              ("getgeneratorstate", "getfullargspec", "unknown"),
                              "Select the inspect function that returns a generator state."))
        elif (isinstance(n, ast.Assign) and assertion and n in root.body and "__wrapped__" in task
              and "unwrap" in task.lower() and "__wrapped__" not in span.body):
            m = re.fullmatch(r"\w+ = inspect\.getfullargspec\((\w+)\)", row.strip())
            if m and m[1] in args:
                obj = m[1]
                code = f'getattr({obj}, "__wrapped__", {obj})'
                edits.append((i, row.replace(f"({obj})", f"({code})"),
                              ("__wrapped__", "__name__", "unknown"),
                              "Which functools.wraps attribute gives the original callable?"))
    if len(edits) != 1:
        return None
    i, replacement, choices, question = edits[0]
    raw, tokens = provider.generate(model, [
        dict(role="system", content="Return one JSON string from the allowed choices."),
        dict(role="user", content=question)], choices=choices)
    if json.loads(raw) != choices[0]:
        raise RejectedFunction("Model declined protocol change", tokens)
    rows[i] = replacement
    return span.merge("".join(rows)), tokens, "model protocol selection"
