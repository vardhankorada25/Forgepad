"""Two explicit check profiles. Never run a repository command on the host."""
import ast
import json
import operator as op
from .core import clean

OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.FloorDiv: op.floordiv,
       ast.Mod: op.mod, ast.Eq: op.eq, ast.NotEq: op.ne, ast.Lt: op.lt, ast.LtE: op.le,
       ast.Gt: op.gt, ast.GtE: op.ge}
CASES = "forgepad.cases.json"


def number(x):
    if type(x) not in (int, bool) or abs(x) > 2**63 - 1:
        raise ValueError("Expected a bounded integer or boolean")
    return x


def expression(node, names, depth=0):
    """Translate a small expression to trusted arithmetic operations only."""
    if depth > 24:
        raise ValueError("Expression too deep")
    sub = lambda n: expression(n, names, depth + 1)
    if isinstance(node, ast.Name) and node.id in names:
        return lambda env: env[node.id]
    if isinstance(node, ast.Constant):
        val = number(node.value)
        return lambda env: val
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        part = sub(node.operand)
        return lambda env: number(-part(env))
    if isinstance(node, ast.IfExp):
        cond, yes, no = sub(node.test), sub(node.body), sub(node.orelse)
        return lambda env: yes(env) if cond(env) else no(env)
    if isinstance(node, ast.BinOp):
        left, right, kind = node.left, node.right, type(node.op)
    elif isinstance(node, ast.Compare) and len(node.ops) == 1:
        left, right, kind = node.left, node.comparators[0], type(node.ops[0])
    else:
        raise ValueError("Only integer arithmetic, comparisons and conditional expressions supported")
    if kind not in OPS:
        raise ValueError("Operation unavailable in cases sandbox")
    a, b = sub(left), sub(right)
    return lambda env: number(OPS[kind](a(env), b(env)))


def functions(text):
    if not text or len(text) > 6000 or clean(text) != text:
        raise ValueError("Expected a small clean Python file")
    tree = ast.parse(text)
    if sum(1 for _ in ast.walk(tree)) > 512:
        raise ValueError("Program too large")
    result = {}
    for f in tree.body:
        if (not isinstance(f, ast.FunctionDef) or f.name in result or f.decorator_list
                or f.returns or getattr(f, "type_params", None) or len(f.body) != 1
                or not isinstance(f.body[0], ast.Return)):
            raise ValueError("Use plain functions with one return statement")
        a = f.args
        names = tuple(arg.arg for arg in a.args)
        if (a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults
                or any(arg.annotation for arg in a.args) or len(set(names)) != len(names)):
            raise ValueError("Use plain positional parameters")
        result[f.name] = names, expression(f.body[0].value, names)
    return result


def case_validator(raw, original=None):
    if not raw or len(raw) > 16000 or clean(raw) != raw:
        raise ValueError("Provide a small " + CASES)
    cases = json.loads(raw)
    if type(cases) is not list or not 1 <= len(cases) <= 100:
        raise ValueError("Provide 1 to 100 cases")
    for row in cases:
        if (type(row) is not list or len(row) != 3 or type(row[0]) is not str
                or not row[0].isascii() or not row[0].isidentifier()
                or type(row[1]) is not list or len(row[1]) > 16):
            raise ValueError("Each case must be [function, [arguments], expected]")
        for n in [*row[1], row[2]]:
            number(n)

    def signature(funcs):
        return {key: value[0] for key, value in funcs.items()}

    expected_names = None
    if original is not None:
        expected_names = signature(functions(original))
        if set(expected_names) != {row[0] for row in cases}:
            raise ValueError("Provide cases for every function in the file and no other functions")
        if any(len(args) != len(expected_names[name]) for name, args, _ in cases):
            raise ValueError("Case argument count differs from the original signature")

    def check(text):
        try:
            funcs = functions(text)
        except (SyntaxError, ValueError, RecursionError):
            return "Use only plain functions with one return using integer arithmetic or comparison."
        if expected_names is not None and signature(funcs) != expected_names:
            return "Preserve the original functions and parameter names"
        for name, args, expected in cases:
            if name not in funcs or len(funcs[name][0]) != len(args):
                return f"Expected function {name} with {len(args)} parameters"
            names, calc = funcs[name]
            try:
                actual = calc(dict(zip(names, args)))
            except (ArithmeticError, ValueError):
                return f"Arithmetic error in {name} for {args}"
            if type(actual) != type(expected) or actual != expected:
                return f"FAIL {name}({', '.join(map(str,args))}) expected {expected}, got {actual}"
        return None
    return check


def validator(project, path, profile, timeout=60, cancelled=None):
    if profile in ("js","lua","ts","rb"):
        from .scripts import script_validator
        return script_validator(project,path,profile,timeout,cancelled)
    if not path.endswith(".py") or not project.read(path):
        raise ValueError("Select an existing Python file")
    if profile == "cases":
        raw, original = project.read(CASES), project.read(path)
        check = case_validator(raw, original)
        def verify():
            if raw != project.read(CASES) or original != project.read(path):
                raise ValueError("Source or cases changed during debugging")
        check.verify = verify
        return check
    if profile == "wasi":
        from .wasi import wasi_validator
        return wasi_validator(project, path, timeout, cancelled)
    if profile == "docker":
        from .container_check import docker_validator
        return docker_validator(project, path, timeout, cancelled)
    raise ValueError("Choose cases, wasi, js, lua, ts, rb or docker. Host commands are disabled in debugging.")
