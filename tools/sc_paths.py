"""Find and run sclang, SuperCollider's language interpreter, for the tools and tests."""

import glob
import os
import pathlib
import shutil
import subprocess
import sys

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
        + "\nInstall SuperCollider 3.13.0, or set SCLANG=/full/path/to/sclang")


def run_sclang(script, *args, timeout=120) -> subprocess.CompletedProcess:
    """Run an .scd file to completion (the script must end with `0.exit`); stderr is merged into stdout."""
    return subprocess.run([str(find_sclang()), str(script), *map(str, args)], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace", timeout=timeout)
