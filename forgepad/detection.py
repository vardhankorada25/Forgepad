"""Rank Python failure locations using per-test execution inside WASI."""
import ast
import json
from dataclasses import dataclass

from .wasi import collect, run_snapshot


@dataclass(frozen=True)
class Finding:
    path: str
    symbol: str
    line: int
    failures: int
    passes: int
    traceback: bool


# Executed only by the pinned guest. Count each function once per test.
TRACE = """
import json
counts = {}
class Coverage(unittest.TextTestResult):
    def startTest(self, test):
        super().startTest(test)
        self.seen = {}
        self.failed = False
        self.passed = False
        self.frames = set()
        sys.setprofile(self.observe)

    def key(self, frame):
        code = frame.f_code
        path = code.co_filename
        if (path.startswith('/app/') and not path.startswith('/app/tests/')
                and code.co_name.isidentifier() and path.endswith('.py')):
            return path[5:], code.co_firstlineno, code.co_name

    def observe(self, frame, event, arg):
        if event == 'call' and len(self.seen) < 4096:
            key = self.key(frame)
            if key:
                self.seen.setdefault(key, len(self.seen))

    def failure(self, err):
        self.failed = True
        tb = err[2]
        last = None
        while tb:
            last = self.key(tb.tb_frame) or last
            tb = tb.tb_next
        if last and hasattr(self, 'frames'):
            self.frames.add(last)

    def addError(self, test, err):
        self.failure(err)
        super().addError(test, err)

    def addFailure(self, test, err):
        self.failure(err)
        super().addFailure(test, err)

    def addSubTest(self, test, subtest, err):
        if err:
            self.failure(err)
        super().addSubTest(test, subtest, err)

    def addSuccess(self, test):
        self.passed = True
        super().addSuccess(test)

    def stopTest(self, test):
        sys.setprofile(None)
        if self.failed or self.passed:
            for key, order in self.seen.items():
                row = counts.setdefault(key, [0, 0, 0, order])
                row[0 if self.failed else 1] += 1
                if key in self.frames:
                    row[2] = 1
        super().stopTest(test)

result = unittest.TextTestRunner(verbosity=1, resultclass=Coverage).run(suite)
def priority(item):
    failed, passed, trace, order = item[1]
    return (-trace, -failed**2/(failed+passed), order)
rows = []
for key, values in sorted(counts.items(), key=priority):
    if values[0]:
        row = list(key) + values[:3]
        if len(json.dumps(rows + [row])) > 3500:
            break
        rows.append(row)
        if len(rows) == 32:
            break
print('FORGEPAD_TRACE', json.dumps(rows), file=sys.stderr)
"""


def validated(files, payload):
    """Guest evidence is advisory. Resolve only against the approved snapshot."""
    if len(payload) > 3500:
        raise ValueError("Oversized guest evidence")
    rows = json.loads(payload)
    if not isinstance(rows, list) or len(rows) > 32:
        raise ValueError("Invalid guest evidence")
    result = []
    parsed = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            continue
        path, line, name, failed, passed, trace = row
        if (not isinstance(path, str) or path not in files or path.startswith("tests/")
                or not path.endswith(".py") or not isinstance(name, str) or not name.isidentifier()
                or any(type(n) is not int or not 0 <= n <= 999999999
                       for n in (line, failed, passed, trace)) or not failed or trace > 1):
            continue
        if path not in parsed:
            try:
                parsed[path] = {(n.name, n.lineno) for n in ast.walk(ast.parse(files[path]))
                                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            except (SyntaxError, RecursionError, ValueError):
                parsed[path] = set()
        if (name, line) in parsed[path]:
            result.append(Finding(path, name, line, failed, passed, bool(trace)))
    return tuple(result)


def detect(project, timeout=60, cancelled=None):
    files = collect(project)
    evidence = []
    issue = run_snapshot(files, timeout, cancelled, trace=evidence.append)
    if files != collect(project):
        raise ValueError("Project changed during detection")
    return issue, validated(files, evidence[0]) if issue and evidence else ()
