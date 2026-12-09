"""Air Strings toolchain doctor: `.venv/bin/python tools/doctor.py`.

Prints a PASS/FAIL table (Python packages, sclang, SC version, sc3-plugins classes, NRT render,
OSC round trip) and exits 1 if any row fails. Run it with TouchDesigner's io/osc_in off: the echo
answers on 7401, the port TD listens on.
"""

import importlib.util
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # so `tools` imports as a package when this file runs as a script
from tools import sc_paths  # noqa: E402

PACKAGES = ("pytest", "numpy", "pythonosc", "soundfile", "scipy", "librosa", "pyloudnorm")
XATTR_FIX = "xattr -dr com.apple.quarantine ~/Library/Application\\ Support/SuperCollider/Extensions/SC3plugins"
SC3PLUGINS_HINT = "install sc3-plugins 3.13.0 (they work with SC 3.14.1, DEC-24) into ~/Library/Application Support/SuperCollider/Extensions/SC3plugins"


def classes_verdict(stdout: str) -> tuple[bool, str]:
    if "DOCTOR_CLASSES_OK" in stdout:
        return True, "all 8 classes resolve"
    missing = re.findall(r"DOCTOR_CLASS_MISSING (\w+)", stdout)
    return False, f"missing: {', '.join(missing) or 'no class report'}; {SC3PLUGINS_HINT}"


def render_verdict(stdout: str, wav: pathlib.Path) -> tuple[bool, str]:
    if "DOCTOR_RENDER_DONE" not in stdout:
        return False, "the NRT render never finished"
    if "not installed" in stdout:
        return False, f"scsynth reports a UGen 'not installed' (Gatekeeper blocking sc3-plugins?): {XATTR_FIX}"
    import numpy as np
    import soundfile as sf
    try:
        x, _ = sf.read(str(wav))
    except (OSError, RuntimeError) as e:
        return False, f"render unreadable ({e}): {XATTR_FIX}"
    peak = float(np.abs(x).max()) if x.size else 0.0
    if not np.isfinite(x).all() or peak <= 0.01:
        return False, f"render silent or non-finite (peak {peak:.3g}): {XATTR_FIX}"
    return True, f"1 s DWGPlucked2 pluck through JPverb, peak {peak:.2f}"


def package_row() -> tuple[str, bool, str]:
    missing = [p for p in PACKAGES if importlib.util.find_spec(p) is None]
    return "Python packages", not missing, f"missing: {' '.join(missing)}" if missing else " ".join(PACKAGES)


def version_verdict(version: str) -> tuple[bool, str]:
    """SuperCollider 3.14.1 or a later 3.14.x (DEC-24). 3.13's scsynth runs its UDP command thread at priority 0 on
    macOS, so a busy machine delays commands by up to seconds; 3.14.0 is untested."""
    parts = version.split(".")
    if len(parts) == 3 and parts[:2] == ["3", "14"] and parts[2].isdigit() and int(parts[2]) >= 1:
        return True, version
    return False, f"{version}: install SuperCollider 3.14.1 (DEC-24: 3.13's scsynth starves its UDP command thread)"


def sc_rows() -> list[tuple[str, bool, str]]:
    try:
        sclang = sc_paths.find_sclang()
    except FileNotFoundError as e:
        return [("sclang", False, " ".join(str(e).split()))]
    rows = [("sclang", True, str(sclang))]
    with tempfile.TemporaryDirectory() as tmp:
        wav = pathlib.Path(tmp) / "doctor.wav"
        try:
            out = sc_paths.run_sclang(ROOT / "sc/tests/doctor.scd", wav).stdout
        except subprocess.TimeoutExpired:
            return rows + [("doctor.scd", False, "sclang timed out after 120 s (a dialog or a hung scsynth?)")]
        render = render_verdict(out, wav)
    m = re.search(r"DOCTOR_SC_VERSION (\S+)", out)
    rows.append(("SC version", *version_verdict(m.group(1) if m else "unknown")))
    rows.append(("sc3-plugins classes", *classes_verdict(out)))
    rows.append(("NRT render", *render))
    return rows


def osc_row() -> tuple[str, bool, str]:
    """Echo on the real ports (57120 in, 7401 back), as TouchDesigner will use them."""
    name = "OSC round trip"
    try:
        from tools.osc_ping import ping
        proc = sc_paths.spawn_sclang(ROOT / "sc/tools/echo.scd", ready="ECHO_READY")
    except (ImportError, FileNotFoundError) as e:
        return name, False, " ".join(str(e).split())
    except RuntimeError as e:
        if "ECHO_WRONG_PORT" in str(e):
            return name, False, "port 57120 is taken (SC IDE or another sclang open?): close it and retry"
        return name, False, str(e).splitlines()[0]
    try:
        r = ping(n=50)
    except OSError as e:
        return name, False, str(e)
    finally:
        proc.kill()
        proc.wait()
    ok = r["lost"] == 0 and r["avg_ms"] < 5.0 and r["p95_ms"] < 10.0
    return name, ok, f"avg {r['avg_ms']:.2f} ms, p95 {r['p95_ms']:.2f} ms, lost {r['lost']}/50"


def main() -> int:
    rows = [package_row(), *sc_rows(), osc_row()]
    print("| Check | Result | Detail |\n|---|---|---|")
    for name, ok, detail in rows:
        print(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    return 0 if all(ok for _, ok, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
