"""Check a local wheel in a disposable environment without downloading packages."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def disconnected():
    if sys.platform != "win32":
        raise SystemExit("Strict adapter check requires Windows")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                    "$ErrorActionPreference='Stop'; if ([System.Net.NetworkInformation."
                    "NetworkInterface]::GetIsNetworkAvailable()) {exit 2}"], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--disconnected", action="store_true")
    parser.add_argument("--local-model", action="store_true")
    args = parser.parse_args()
    if args.disconnected:
        disconnected()
    wheel = args.wheel.resolve(strict=True)
    if not wheel.name.startswith("forgepad-") or wheel.suffix != ".whl":
        parser.error("Select a trusted Forgepad wheel")
    print("Wheel SHA256", hashlib.sha256(wheel.read_bytes()).hexdigest(), flush=True)
    scripts = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        env = dict(os.environ, FORGEPAD_HOME=str(folder / "state"),
                   TEMP=temp, TMP=temp, TMPDIR=temp, PIP_CONFIG_FILE=os.devnull)
        env.pop("FORGEPAD_KEY", None)

        def run(*command):
            subprocess.run(command, check=True, cwd=folder, env=env, timeout=600)

        run(sys.executable, "-IB", "-m", "venv", "--without-pip", "env")
        python = folder / "env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run(sys.executable, "-IB", "-m", "pip", "--isolated", "--disable-pip-version-check",
            "--python", python, "install", "--no-index", "--no-deps", "--no-cache-dir", wheel)
        run(python, "-IB", scripts / "isolation_check.py")
        if args.local_model or args.disconnected:
            for script in ("offline_test.py", "sdk_check.py"):
                run(python, "-IB", "-c",
                    "import runpy,sys,forgepad; sys.path.append(sys.argv[1]); "
                    "runpy.run_path(sys.argv[2],run_name='__main__')", scripts, scripts / script)
    if args.disconnected:
        disconnected()
        print("Windows reported no network at both checks. Verify cold boot separately.")
    else:
        print("Installation check passed. Physical disconnection was not tested.")


if __name__ == "__main__":
    main()
