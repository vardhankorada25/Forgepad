"""Opt-in local Docker. No mounts, downloads, inherited context or host fallback."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import threading
import time
import uuid
from .core import clean


def snapshot(project, target=None, replacement=None):
    buf = io.BytesIO()
    matched = target is None
    with tarfile.open(fileobj=buf, mode="w") as archive:
        for name in project.files():
            if not name.endswith((".py", ".json", ".toml", ".txt", ".csv")):
                continue
            value = project.read(name)
            if name == target:
                matched = True
                value = replacement
            if value is None or clean(value) != value:
                raise ValueError("Missing or sensitive file: " + name)
            raw = value.encode()
            if buf.tell() + len(raw) > 16_000_000:
                raise ValueError("Test snapshot exceeds 16 MB")
            item = tarfile.TarInfo(name)
            item.size = len(raw)
            item.mode = 0o600
            archive.addfile(item, io.BytesIO(raw))
    if not matched:
        raise ValueError("Target outside filtered test snapshot")
    return buf.getvalue()


def local(docker):
    endpoint = "npipe:////./pipe/docker_engine" if os.name == "nt" else "unix:///var/run/docker.sock"
    # Use a fresh nonexistent directory, preventing inherited Docker proxy settings.
    import tempfile
    config = Path(tempfile.gettempdir()) / ("forgepad-config-" + uuid.uuid4().hex)
    return [docker, "--host", endpoint, "--config", str(config)]


SUITE = """import unittest,sys
suite=unittest.defaultTestLoader.discover('tests')
if not suite.countTestCases(): sys.exit(3)
r=unittest.TextTestRunner().run(suite)
if r.testsRun <= len(r.skipped): sys.exit(3)
sys.exit(0 if r.wasSuccessful() else 1)
"""


def test_command(docker, name):
    return local(docker) + ["run", "--rm", "--pull=never", "--name", name, "--network=none",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--user=65534:65534", "--cpus=1", "--pids-limit=48", "--memory=384m",
            "--memory-swap=384m", "--log-driver=none", "--ulimit", "nofile=128:128",
            "--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777", "-i", "python:3.12-slim",
            "sh", "-ec", 'cd /tmp; tar -xf - || exit 4; exec python -B -c "$1"', "run", SUITE]


def execute(docker, data, timeout, cancelled):
    if not 1 <= timeout <= 600:
        raise ValueError("Timeout out of range")
    name = "forgepad-" + uuid.uuid4().hex
    env = {k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR","PATH","TEMP","TMP")}
    options = dict(env=env, cwd=Path(docker).parent)
    p = subprocess.Popen(test_command(docker, name), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, **options)
    tail = bytearray()

    def feed():
        try:
            with p.stdin:
                p.stdin.write(data)
        except OSError:
            pass

    def drain():
        with p.stdout:
            while chunk := p.stdout.read1(8192):
                tail.extend(chunk)
                del tail[:-8192]

    workers = [threading.Thread(target=f, daemon=True) for f in (feed, drain)]
    try:
        for worker in workers:
            worker.start()
        end = time.monotonic() + timeout
        while p.poll() is None:
            if cancelled and cancelled.is_set():
                raise InterruptedError("Sandbox cancelled")
            if time.monotonic() >= end:
                raise TimeoutError("Sandbox timed out")
            time.sleep(.05)
    except BaseException:
        p.kill()
        p.wait()
        subprocess.run(local(docker)+["rm", "-f", name], timeout=10, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, **options)
        raise
    finally:
        for worker in workers:
            if worker.ident:
                worker.join(2)
    text = clean(tail.decode(errors="replace"))[-2000:]
    if p.returncode not in (0, 1) or "Ran " not in text:
        raise RuntimeError("Docker check failed or no tests ran. " + text)
    return None if not p.returncode else text


def docker_validator(project, target, timeout=60, cancelled=None):
    docker = shutil.which("docker")
    if not docker or not Path(docker).is_absolute():
        raise ValueError("Docker unavailable. No fallback to host execution.")
    import hashlib
    def fingerprint():
        return hashlib.sha256(snapshot(project)).digest()
    initial = fingerprint()
    def verify():
        if fingerprint() != initial:
            raise ValueError("Docker snapshot changed during debugging")
    def check(source):
        payload = snapshot(project, target, source)
        verify()
        result = execute(docker, payload, timeout, cancelled)
        verify()
        return result
    check.verify = verify
    return check


def check_container(project):
    error = docker_validator(project, None)(None)
    print(error or "Docker tests passed")
    return int(bool(error))
