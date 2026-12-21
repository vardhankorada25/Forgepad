"""Opt-in arithmetic repairs on pinned npm modules inside QuickJS WASI."""
import hashlib
import io
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import uuid

from forgepad import Client
from forgepad.core import clean
from forgepad.scripts import script_validator
from offline_test import restrict

# Package, release, source digest, line, original, mutation, requirement, custom checks.
CASES = [
    ("lodash.multiply", "4.9.0", "a031cb5972daefee05159a4209e6070e0842282443883596c76c5d84c2ce5701",
     181, " * ", " + ", "Return the product of the two inputs.",
     "check(subject(6,4),24); check(subject(-3,2),-6); check(subject(3,0),0);"),
    ("lodash.divide", "4.9.0", "66a18f0b0ec6e79d50b6b3dbf086d2f032f093b09fab1b7b89eb5ac5e4590502",
     181, " / ", " * ", "Return the quotient of dividend and divisor.",
     "check(subject(6,4),1.5); check(subject(-6,2),-3); check(subject(2,0),Infinity);"),
    ("left-pad", "1.3.0", "32641b6b3c2bd800bcc8283205ee27426aed2559f1e8eb7d9377530f62292686",
     26, " - ", " + ", "Compute how many characters are missing from the desired length.",
     "check(subject('a',3),'  a'); check(subject('abc',2),'abc'); check(subject(7,3,'0'),'007');"),
    ("is-sorted", "1.0.5", "37cd3bf4967229105ba0cf8b088ccc94f4d1566da48d8cae37111f83032c45d2",
     2, " - ", " + ", "The default comparator should sort numbers in ascending order.",
     "check(subject([1,2,2]),true); check(subject([2,1]),false); check(subject([-1,-2]),false);"),
    ("repeat-string", "1.6.1", "509a218c8ba3cce362766648edcc2f18d93fab95f960215410302ceb7f6103fa",
     50, " * ", " + ", "Compute the final length of a string repeated num times.",
     "check(subject('ab',4),'abababab'); check(subject('abc',3),'abcabcabc'); check(subject('z',1),'z');"),
    ("is-power-of-two", "1.0.0", "cd7cd6862c5369a5d98ae3e5886ebf8ec1b0cb3ef4a212a6576b85e2fd8bcde9",
     4, " - ", " + ", "Clear the lowest set bit to detect powers of two. Keep zero excluded.",
     "check(subject(0),false); check(subject(8),true); check(subject(3),false); check(subject(1),true);"),
]


def fetch(name, version, digest):
    url = f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz"
    with urllib.request.urlopen(url, timeout=25) as response:
        data = response.read(1_000_000)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        entry = archive.getmember("package/index.js")
        if not entry.isfile() or entry.size > 100000:
            raise ValueError("Unexpected package member")
        raw = archive.extractfile(entry).read()
    if hashlib.sha256(raw).hexdigest() != digest or clean(raw.decode()) != raw.decode():
        raise ValueError("Unverified module")
    return raw.decode()


def trial(case, code, model):
    name, _, _, line, original, defect, task, tests = case
    base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
    root = base / "subject"
    root.mkdir(parents=True)
    try:
        lines = code.splitlines(keepends=True)
        if lines[line-1].count(original) != 1:
            raise ValueError("Mutation target changed")
        lines[line-1] = lines[line-1].replace(original, defect)
        broken = "".join(lines)
        path = root / "index.js"
        path.write_bytes(broken.encode())
        (root / "forgepad.test.js").write_bytes(tests.encode())
        with Client(root, model=model, state=base/"state") as client:
            check = script_validator(client._project, path.name, "js")
            if check(code) is not None or not check(broken):
                raise RuntimeError("Invalid baseline for " + name)
            outcomes = []
            try:
                change = client.debug(path.name, "Fix the arithmetic operator. " + task,
                    profile="js", symbol=f"L{line}-{line}", attempts=2,
                    approve_wasi=lambda folder, n: folder == root.resolve() and n <= 3,
                    on_check=outcomes.append)
            except (ValueError, SyntaxError) as exc:
                print(name, "rejected", str(exc)[:100], flush=True)
                return False, False
            finally:
                if path.read_bytes() != broken.encode():
                    raise RuntimeError("Source changed during debug")
            exact = bool(change and change.after == code and outcomes[0] and not outcomes[-1])
            print(name, "exact", exact, "attempts", len(outcomes)-1, client.repair_method,
                  client.usage, flush=True)
            return exact, exact and len(outcomes) == 2
    finally:
        shutil.rmtree(base)


def main(model):
    samples = [(case, fetch(*case[:3])) for case in CASES]
    sys.addaudithook(restrict)
    results = [trial(case, code, model) for case, code in samples]
    print(model, "exact", sum(x for x, _ in results), "first try", sum(y for _, y in results),
          "out of", len(results))
    if not all(x for x, _ in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "qwen2.5-coder:1.5b")
