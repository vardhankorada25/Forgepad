"""Approved host checks with a bounded output tail and process-tree cleanup."""
import os
import signal
import subprocess
import sys
import threading
import time

from .core import clean

# No inherited provider credentials, Python import overrides or proxy credentials.
ALLOWED = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR",
           "COMSPEC", "LANG", "LC_ALL", "HOME", "USERPROFILE", "LOCALAPPDATA",
           "APPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "SYSTEMDRIVE", "VIRTUAL_ENV"}

# Start the command only after its launcher has joined our Windows Job Object.
LAUNCH = """import subprocess,sys
if sys.stdin.buffer.read(1) != b'1':
    sys.exit(125)
sys.exit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL))
"""


class WindowsJob:
    def __init__(self, proc):
        import ctypes as c
        from ctypes import wintypes as w
        api = self.api = c.WinDLL("kernel32", use_last_error=True)
        api.CreateJobObjectW.restype = w.HANDLE
        api.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        api.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
        api.CloseHandle.argtypes = [w.HANDLE]
        self.handle = api.CreateJobObjectW(None, None)
        if not self.handle:
            raise c.WinError(c.get_last_error())
        if not api.AssignProcessToJobObject(self.handle, int(proc._handle)):
            error = c.WinError(c.get_last_error())
            api.CloseHandle(self.handle)
            raise error

    def close(self):
        self.api.TerminateJobObject(self.handle, 125)
        self.api.CloseHandle(self.handle)


def run(root, argv, timeout=60, cancelled=None):
    if not argv or not 0 < timeout <= 600:
        raise ValueError("Choose a command and timeout up to 600 seconds")
    win = os.name == "nt"
    env = {k: v for k, v in os.environ.items() if k.upper() in ALLOWED}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.Popen([sys.executable, "-I", "-S", "-c", LAUNCH, *argv] if win else argv,
                            cwd=root, env=env, stdin=subprocess.PIPE if win else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=not win, creationflags=0x08000000 if win else 0)
    tail = bytearray()

    def drain():
        while chunk := proc.stdout.read1(8192):
            tail.extend(chunk)
            del tail[:-16384]

    job = None
    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        if win:
            job = WindowsJob(proc)
            proc.stdin.write(b"1")
            proc.stdin.close()
        deadline = time.monotonic() + timeout
        while proc.poll() is None:
            if cancelled and cancelled.is_set():
                return 130, "Cancelled"
            if time.monotonic() >= deadline:
                return 124, "Check timed out"
            time.sleep(.04)
    finally:
        if job:
            job.close()
        elif win:
            proc.kill()
            proc.stdin.close()
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        proc.wait()
        reader.join(2)
        if not reader.is_alive():
            proc.stdout.close()
    output = clean(tail.decode(errors="replace").replace("\r\n", "\n"))
    return proc.returncode, output[-4000:]
