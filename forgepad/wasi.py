"""Pinned WASI profile. A fresh capability-limited guest per check."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
import uuid
import zipfile
from .core import clean, safe_name

# Wasmtime 51.0.0 wheels. An unknown host must never fall through to a different build.
ENGINES = {
    "win-amd64": (
        "https://files.pythonhosted.org/packages/8c/77/4ab35eab43a4c333c19b41c6150335444b95cb45069959e3ea73b3b6ad7b/wasmtime-51.0.0-py3-none-win_amd64.whl",
        "ee0f1c5da515e1b8caaeb755102421a610704777830771d06290fb1e37a9cc49"),
    "linux-x86_64": (
        "https://files.pythonhosted.org/packages/37/86/b15ec450e98047a9a468f6c883ebe3fba259ea6ddd2503f20aa450c3e957/wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl",
        "cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c"),
    "linux-aarch64": (
        "https://files.pythonhosted.org/packages/71/a3/44a3ece3508bd475c20932bb5a7574126c9b68b1a2c41055c53f38b5c1e5/wasmtime-51.0.0-py3-none-manylinux2014_aarch64.whl",
        "4c1ea115c98b1b0fe6dca5f7feb72691ec570fd153a6f9402920233118cacadb"),
    "darwin-x86_64": (
        "https://files.pythonhosted.org/packages/ad/45/54af6bf5e3203cd939dde8b82bafcbdefb0c397643ad8809a0a666e82a6d/wasmtime-51.0.0-py3-none-macosx_10_13_x86_64.whl",
        "caa082345cef1a9d70d493a105f620e3c881b9e9a515b153b1d4a5e5bc14e5aa"),
    "darwin-arm64": (
        "https://files.pythonhosted.org/packages/5f/96/60eac32aa363bdca05eb0ae306e180530fc9778ce14412d0374fe808ade9/wasmtime-51.0.0-py3-none-macosx_11_0_arm64.whl",
        "ace48412f269c8f29eb9f160b5259c7895720f986f99a8e84a625bba2d457913"),
}


def engine_key():
    import platform
    if sys.platform == "darwin":
        return "darwin-" + platform.machine().lower()
    return sysconfig.get_platform()


def engine_package():
    key = engine_key()
    if key not in ENGINES:
        raise RuntimeError("Unsupported WASI host " + key)
    return ENGINES[key]


ARCHIVES = {
    "py.zip": "5c16423350e8ea3fc91d197ba17a3bff79e3ff17e4378c8e47f8f69be277ae09",
}

SCRIPTS = {
    "js": ("qjs.wasm", "2c218412cb8b17e46ee91bea7556ec38f5b9b6bd6312fddd3ceeed14aa71eaaa"),
    "lua": ("lua.wasm", "02754c9822caf5112e9a2ccaec3dd29076bf37b51d65cb886ae1606389370c84"),
}

SCRIPTS["ts"] = SCRIPTS["js"]
SCRIPTS["rb"] = ("ruby.wasm", "32f8762e7b7690d16fda2e464f3ada6a5cef79dee4994df403d7314f5fe53d67")
TSC_HASH = "dd17428736a07e1db1a138d8a14295ddb2699ba780ee15038acdd2c6da5373a0"

# This fixed harness runs INSIDE wasm. No project content goes in host code.
SUITE = """
import sys, unittest, os
sys.path.extend(['/app', '/app/src'])
suite = unittest.defaultTestLoader.discover('/app/tests')
result = unittest.TextTestRunner(verbosity=1).run(suite)
if result.testsRun <= len(result.skipped):
    sys.exit(3)
print('FORGEPAD_TESTS', result.testsRun, len(result.skipped), file=sys.stderr, flush=True)
sys.exit(0 if result.wasSuccessful() else 1)
"""

WORKER = r"""
import sys, platform, sysconfig, faulthandler
faulthandler.enable()
if sysconfig.get_platform() == 'win-amd64' and not platform.machine():
    platform.machine = lambda: 'AMD64'
sys.path.insert(0,'runtime')
import wasmtime as w
cfg = w.Config()
cfg.cranelift_opt_level = 'none'
cfg.consume_fuel = True
mac_script = sys.platform == "darwin" and bool(SCRIPT)
if mac_script:
    # Avoid background compiler threads and Mach exception ports in this
    # single-use worker. Wasmtime still handles guest traps via signals.
    cfg.parallel_compilation = False
    cfg.macos_use_mach_ports = False
engine = w.Engine(cfg)
module = w.Module.from_file(engine, 'runtime/'+BINARY)
tail = bytearray()
def drain(chunk):
    tail.extend(chunk[-8192:])
    del tail[:-8192]
with w.Store(engine) as store:
    store.set_limits(memory_size=128*1024*1024)
    store.set_fuel(30000000000)
    c = w.WasiConfig()
    if not SCRIPT:
        c.preopen_dir('runtime/lib','/lib',fs_mutable=False)
    c.preopen_dir('app','/app',fs_mutable=False)
    if SCRIPT:
        c.argv = [SCRIPT,'/app/main.'+SCRIPT]
        if SCRIPT == "rb":
            c.argv = ['ruby','--disable-gems','/app/main.rb']
        c.stdout_custom = drain
    else:
        c.argv = ['/python','-P','-B','-S','-c',SUITE]
        c.env = [('PYTHONHOME','/')]
    c.stderr_custom = drain
    store.set_wasi(c)
    linker = w.Linker(engine)
    linker.define_wasi()
    if SCRIPT == "lua":
        for imp in module.imports:
            if imp.module == "wasi_unstable":
                linker.define(store,imp.module,imp.name,linker.get(store,"wasi_snapshot_preview1",imp.name))
    inst = linker.instantiate(store,module)
    status = 0
    try:
        inst.exports(store)['_start'](store)
    except w.ExitTrap as e:
        status = e.code
    except w.Trap:
        status = 4
    sys.stdout.buffer.write(tail)
    sys.stdout.buffer.flush()
    # Release native resources while the Python output callbacks are still live.
    linker.close()
module.close()
engine.close()
code = status if status in (0,1,3,4) else 5
if mac_script:
    # Output was flushed and native resources closed above. Avoid running
    # interpreter finalizers after native callback teardown.
    import os
    os._exit(code)
sys.exit(code)
"""


def runtime_path():
    return Path(os.environ.get("FORGEPAD_WASI", Path(__file__).resolve().parents[1]/"runtime-wasi"))


def verified_archive(name, digest):
    archive = runtime_path()/name
    if not archive.is_file() or archive.stat().st_size > 25_000_000:
        raise ValueError("Missing WASI runtime. See WASI.md. No host fallback.")
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("WASI runtime integrity check failed")
    return data


def unpack(folder, script=None):
    guest = ARCHIVES if not script else dict([SCRIPTS[script]])
    archives = {"rt.whl": engine_package()[1], **guest}
    for name, digest in archives.items():
        data = verified_archive(name, digest)
        if name.endswith(".wasm"):
            (folder/name).write_bytes(data)
            continue
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if name == "py.zip":
                z.extract("python.wasm",folder)
                z.extract("lib/python3.15/os.py",folder)
                with zipfile.ZipFile(folder/"lib/python315.zip","w") as lib:
                    for entry in z.namelist():
                        if entry.startswith("lib/python3.15/") and not entry.endswith("/"):
                            lib.writestr(entry.removeprefix("lib/python3.15/"),z.read(entry))
            else:
                z.extractall(folder)


def collect(project):
    files = {}
    size = 0
    for name in project.files():
        if not name.endswith((".py", ".json", ".txt", ".csv", ".toml")):
            continue
        if not safe_name(name) or "\\" in name:
            raise ValueError("Unsafe snapshot path")
        value = project.read(name)
        if value is None or clean(value) != value:
            raise ValueError("Missing or sensitive file in WASI snapshot")
        size += len(value.encode())
        if size > 8_000_000:
            raise ValueError("WASI snapshot exceeds 8 MB")
        files[name] = value
    if not any(n.startswith("tests/") and n.endswith(".py") for n in files):
        raise ValueError("Expected unittest files under tests/")
    return files


def run_snapshot(files, timeout, cancelled=None, report=None, *, script=None, trace=None):
    import re
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise ValueError("Timeout must be 1 to 600 seconds")
    base = Path(tempfile.gettempdir())/uuid.uuid4().hex
    base.mkdir(mode=0o777 if os.name == "nt" else 0o700)
    try:
        unpack(base/"runtime",script)
        for name, source in files.items():
            if not safe_name(name) or "\\" in name:
                raise ValueError("Unsafe snapshot path")
            path = base/"app"/name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(source.encode())
        env = {k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR")}
        env.update(TEMP=str(base), TMP=str(base))
        binary = SCRIPTS[script][0] if script else "python.wasm"
        config = f"SCRIPT={script!r}\nBINARY={binary!r}\n"
        harness = SUITE
        if trace is not None:
            from .detection import TRACE
            harness = SUITE.replace("result = unittest.TextTestRunner(verbosity=1).run(suite)", TRACE)
        cmd = [sys.executable, "-I", "-S", "-B", "-c", config+"SUITE="+repr(harness)+"\n"+WORKER]
        with subprocess.Popen(cmd, cwd=base, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
            end = time.monotonic()+timeout
            try:
                while True:
                    if cancelled and cancelled.is_set():
                        raise InterruptedError("WASI check cancelled")
                    if time.monotonic() >= end:
                        raise TimeoutError("WASI worker timed out")
                    try:
                        out, errors = p.communicate(timeout=.1)
                        break
                    except subprocess.TimeoutExpired:
                        continue
            except BaseException:
                p.kill()
                p.communicate()
                raise
        text = clean(out.decode("utf8", "replace")).strip()
        if script:
            if errors or p.returncode not in (0,1,2,4):
                raise RuntimeError(f"Script worker failed. Exit {p.returncode}. Profile {script}. "+clean(errors.decode(errors="replace"))[-400:])
            marker = re.search(r"(?m)^FORGEPAD_CHECKS ([1-9]\d{0,5}) ([01])\Z",text)
            if p.returncode or not marker:
                return text[-900:]+" Script failed, trapped or ran no checks"
            if report:
                report(int(marker.group(1)),0)
            if marker.group(2)=="1":
                return text[:marker.start()].strip()[-900:] or "Checks failed"
            return None
        if p.returncode == 4:
            raise RuntimeError("WASI trapped or exhausted its execution budget")
        if p.returncode == 3:
            raise RuntimeError("No active unittest cases ran")
        marker = re.search(r"(?m)^FORGEPAD_TESTS ([1-9]\d{0,8}) (\d{1,9})\Z", text)
        if p.returncode not in (0,1) or errors or not marker:
            detail = clean(errors.decode("utf8", "replace")) or text
            raise RuntimeError("WASI suite did not complete. " + detail[-400:])
        if trace is not None:
            prefix, _, payload = text[:marker.start()].rstrip().rpartition("\nFORGEPAD_TRACE ")
            if not payload or "\n" in payload:
                raise RuntimeError("Missing execution evidence")
            trace(payload)
            text = prefix
        total, skipped = map(int,marker.groups())
        if total <= skipped:
            raise RuntimeError("No active unittest cases ran")
        if report:
            report(total, skipped)
        if p.returncode:
            detail = text[:marker.start()].replace("\r","\n").strip()
            if detail.startswith("WARN: Could not find the platform standard library directory!"):
                detail = detail.partition("\n")[2]
            return detail[-1200:] or "Tests failed"
        return None
    finally:
        shutil.rmtree(base)


def wasi_validator(project, target, timeout=60, cancelled=None):
    files = collect(project)
    if target is not None and (not target.endswith(".py") or target not in files or target.startswith("tests/")):
        raise ValueError("Select a Python source file outside tests/")
    def record(total, skipped):
        active = total - skipped
        if active < check.minimum:
            raise RuntimeError("Fewer active tests than the baseline")
        check.minimum = active if not check.minimum else check.minimum
        check.summary = f"{active} active, {skipped} skipped"

    def check(source):
        if cancelled and cancelled.is_set():
            raise InterruptedError("WASI check cancelled")
        if source is not None and (clean(source) != source or len(source.encode()) > 100000):
            raise ValueError("Unsafe or oversized replacement")
        data = files if target is None else {**files, target:source}
        issue = run_snapshot(data, timeout, cancelled, record)
        verify()
        return issue

    def verify():
        if files != collect(project):
            raise ValueError("Project or tests changed during WASI debugging")
    check.verify = verify
    check.minimum = 0
    check.summary = ''
    return check
