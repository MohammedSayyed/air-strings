"""Find and run sclang, SuperCollider's language interpreter, for the tools and tests."""

import glob
import os
import pathlib
import plistlib
import shutil
import subprocess
import sys
import threading
import time

if sys.platform == "darwin":
    DEFAULT_PATHS = [pathlib.Path("/Applications/SuperCollider.app/Contents/MacOS/sclang"),
                     pathlib.Path.home() / "Applications/SuperCollider.app/Contents/MacOS/sclang"]
elif sys.platform == "win32":
    DEFAULT_PATHS = [pathlib.Path(p) for p in sorted(glob.glob("C:/Program Files/SuperCollider*/sclang.exe"))]
else:
    DEFAULT_PATHS = [pathlib.Path("/usr/bin/sclang"), pathlib.Path("/usr/local/bin/sclang")]


def find_sclang() -> pathlib.Path:
    """$SCLANG first, then PATH, then the platform's default install folders."""
    tried = [pathlib.Path(p) for p in (os.environ.get("SCLANG"), shutil.which("sclang")) if p]
    tried += DEFAULT_PATHS
    for path in tried:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "sclang not found. Looked in ($SCLANG, then PATH, then the default install folders):\n  "
        + "\n  ".join(str(p) for p in tried)
        + "\nInstall SuperCollider 3.14.1 (DEC-24), or set SCLANG=/full/path/to/sclang")


def sc_version() -> str:
    """The SuperCollider version of the sclang find_sclang() picks: the app bundle's version on macOS; elsewhere the
    binary's size and mtime (shortcut: not a version number off macOS, but it still changes when SC is reinstalled)."""
    sclang = find_sclang()
    plist = sclang.parents[1] / "Info.plist"
    if plist.is_file():
        return plistlib.loads(plist.read_bytes())["CFBundleShortVersionString"]
    st = sclang.stat()
    return f"{st.st_size}-{int(st.st_mtime)}"


def run_sclang(script, *args, timeout=120) -> subprocess.CompletedProcess:
    """Run an .scd file to completion (the script must end with `0.exit`); stderr is merged into stdout."""
    return subprocess.run([str(find_sclang()), str(script), *map(str, args)], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace", timeout=timeout)


def spawn_sclang(script, *args, ready: str, timeout: float = 30.0, env: dict | None = None) -> subprocess.Popen:
    """Start a long-running .scd and return once it prints `ready`; the caller kills it when done.
    `env` adds to the inherited environment. Everything sclang prints is kept in `proc.lines`."""
    proc = subprocess.Popen([str(find_sclang()), str(script), *map(str, args)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace",
                            env={**os.environ, **env} if env else None)
    lines = proc.lines = []

    def drain():  # for the process's whole life: a full stdout pipe would block sclang
        for line in proc.stdout:
            lines.append(line)

    pump = threading.Thread(target=drain, daemon=True)
    pump.start()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and proc.poll() is None:
        if any(ready in line for line in lines):
            return proc
        time.sleep(0.05)
    proc.kill()
    proc.wait()
    pump.join(timeout=5)  # collect what it printed before exiting (e.g. ECHO_WRONG_PORT)
    raise RuntimeError(f"sclang {script} did not print {ready}:\n" + "".join(lines[-30:]))
