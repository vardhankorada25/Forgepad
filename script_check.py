"""Full upstream modules. Test clean code, inject a fault, evaluate local proposals."""
import sys
import tempfile
import shutil
import uuid
from pathlib import Path
from forgepad import Client
from forgepad.scripts import script_validator
from offline_test import restrict

EXTRA = [
    ('clamp', 'index.js', 'L5-5', 'value < min', 'value > min', 'Clamp values below the lower bound to min. Preserve values inside the interval and cap larger values at max.'),
    ('is-natural-number', 'index.js', 'L30-30', 'val >= 1', 'val > 1', 'Accept all positive safe integers including one. Preserve option handling.'),
    ('is-positive', 'index.js', 'L3-3', 'n > 0', 'n >= 0', 'Only strictly positive numbers qualify. Reject zero and preserve the type check.'),
]

SAMPLES = EXTRA + [
    ("last","array-last.ts","L34-34","return array.at(-1);","return array.at(0);",
     "Return the last item with array.at using index -1. Keep the tab and semicolon."),
    ("multiple","multiple.rb","L10-10","self % number == 0","self % number != 0",
     "Divisibility means the remainder equals zero. Preserve the ternary expression and indentation."),
    ("numeric","index.js","L11-13","num - num === 0","num - num !== 0",
     "Accept finite numbers, including zero and negatives. Reject NaN and infinity. Only fix the comparison."),
    ("duration", "ms.js", "L7-7", "h = m * 60", "h = m * 30",
     "Fix hours to minutes. Use 60 minutes per hour. Keep var h and m."),
    ("serialize", "json.lua", "L54-56", 'return "null"', 'return "nil"',
     "JSON encodes Lua nil as the string null. Preserve the local function signature."),
]

def main(samples=SAMPLES):
    if not __debug__:
        raise RuntimeError("Run this check with assertions enabled")
    sys.addaudithook(restrict)
    for folder, name, span, original, defect, task in samples:
        root = Path(tempfile.gettempdir())/uuid.uuid4().hex
        root.mkdir()
        try:
            repo = root/"subject"
            shutil.copytree(Path(__file__).parent/"examples"/folder, repo)
            path = repo/name
            profile = path.suffix[1:]
            with Client(repo,state=root/"state") as client:
                check = script_validator(client._project,name,profile)
                code = path.read_bytes().decode()
                assert code.count(original)==1 and check(code) is None
                broken = code.replace(original,defect)
                print(name, check.summary, check(broken),flush=True)
                path.write_bytes(broken.encode())
                checks=[]
                change = client.debug(name,task,profile=profile,attempts=2,symbol=span,
                                      approve_wasi=lambda p,n:p==repo.resolve() and n<=3,on_check=checks.append)
                assert change and checks[0] and checks[-1] is None and path.read_bytes()==broken.encode()
                print(client.repair_method,change.patch,client.usage,flush=True)
                assert client.apply(change,approve=lambda p:p.after==code)
                assert path.read_bytes()==code.encode()
                assert client.apply(client.undo(name),approve=lambda p:p.after==broken)
                assert path.read_bytes()==broken.encode()
                print("Exact repair, save and undo passed",flush=True)
        finally:
            shutil.rmtree(root)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--comparisons", action="store_true", help="Only test the three comparison fixtures")
    args = parser.parse_args()
    main(EXTRA if args.comparisons else SAMPLES)
