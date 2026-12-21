"""Single-file script tests in a disposable WASI guest."""
from .core import clean
from .wasi import run_snapshot, SCRIPTS

JS = """
const module = {exports:{}};
(function(exports, module) {
SOURCE
})(module.exports, module);
const subject = module.exports;
let count = 0, failed = false;
function check(actual, expected) {
  count++;
  if (!Object.is(actual, expected)) {
    failed = true;
    print("case "+count+": expected "+String(expected)+", got "+String(actual));
  }
}
TESTS
print("\\nFORGEPAD_CHECKS "+count+" "+Number(failed));
"""
LUA = """
local subject = dofile('/app/subject.lua')
local count = 0
local failed = 0
local function check(actual, expected)
  count = count + 1
  if actual ~= expected then
    print("case "..count..": expected "..tostring(expected)..", got "..tostring(actual))
    failed = 1
  end
end
TESTS
print("\\nFORGEPAD_CHECKS "..count.." "..failed)
"""

RUBY = """
$count = $failed = 0
def check(actual, expected)
  $count += 1
  unless actual == expected
    puts "case #{$count}: expected #{expected.inspect}, got #{actual.inspect}"
    $failed = 1
  end
end
load "/app/subject.rb"
TESTS
puts "\\nFORGEPAD_CHECKS #{$count} #{$failed}"
"""

def transpile_in_guest(source):
    import hashlib
    import json
    from .wasi import runtime_path, TSC_HASH
    with (runtime_path()/"ts.js").open("rb") as f:
        compiler = f.read(10_000_001)
    if hashlib.sha256(compiler).hexdigest() != TSC_HASH:
        raise ValueError("TypeScript compiler integrity check failed")
    return "const tsCompiler = (function(module,exports){\n" + compiler.decode("utf-8-sig") + """
return ts;
})(undefined,undefined);
const result = tsCompiler.transpileModule(""" + json.dumps(source) + """, {
  reportDiagnostics:true,
  compilerOptions:{target:tsCompiler.ScriptTarget.ES2020,module:tsCompiler.ModuleKind.CommonJS}
});
if (result.diagnostics.length) throw Error(result.diagnostics[0].messageText);
eval(result.outputText);
"""

def bundle(profile, source, tests):
    for value in (source,tests):
        if not value or not value.strip() or clean(value)!=value or len(value.encode())>100000:
            raise ValueError("Expected nonempty, non-sensitive source and tests under 100 KB")
    if profile == "rb":
        return {"main.rb":RUBY.replace("TESTS",tests),"subject.rb":source}
    if profile in ("js","ts"):
        if profile == "ts":
            source = transpile_in_guest(source)
        before, after = JS.split("SOURCE")
        return {"main."+profile: before+source+after.replace("TESTS",tests)}
    if profile == "lua":
        return {"main.lua":LUA.replace("TESTS",tests),"subject.lua":source}
    raise ValueError("Unknown script profile")


def script_validator(project, path, profile, timeout=60, cancelled=None):
    from pathlib import PurePosixPath
    file = PurePosixPath(path)
    if profile not in SCRIPTS or file.suffix != "." + profile or file.stem.lower().endswith(".test"):
        raise ValueError("Choose a matching script source file")

    def resolve_test():
        names = set(project.files())
        generic = "forgepad.test." + profile
        local = {str(file.with_suffix(".test." + profile)), str(file.with_name(generic))}
        options = local.intersection(names) or ({generic} & names)
        if path not in names or len(options) != 1:
            raise ValueError("Include the source file and one matching test suite")
        return options.pop()

    test = resolve_test()
    old, tests = project.read(path), project.read(test)
    bundle(profile,old,tests)

    def record(total, skipped):
        if total < check.minimum:
            raise RuntimeError("Fewer checks than baseline")
        check.minimum = check.minimum or total
        check.summary = f"{total} checks"

    def check(source):
        result = run_snapshot(bundle(profile,source,tests),timeout,cancelled,record,script=profile)
        verify()
        return result

    def verify():
        if resolve_test() != test or old != project.read(path) or tests != project.read(test):
            raise ValueError("Script or tests changed during debugging")
    check.verify = verify
    check.minimum = 0
    check.summary = ""
    return check
