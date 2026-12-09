"""G1 live timing check (DEC-23, option (a)): tests/sc/test_live_timing.py 5 times in a row on a quiet machine, with the
load average before each run and the `late` bundles scsynth reported during it. Run from the repo root:

    .venv/bin/python -m docs.gates.G1.live_timing_runs > docs/gates/G1/pytest_live_timing.txt
"""
import os
import subprocess
import sys

from tools.nrt import ROOT
from tools.sc_paths import find_sclang

LOG = ROOT / "out" / "engine.log"
RUNS = 5


def main():
    print(f"sclang: {find_sclang()}")
    passed = 0
    for i in range(1, RUNS + 1):
        load = os.getloadavg()
        before = LOG.read_text().count("\n") if LOG.exists() else 0
        r = subprocess.run([sys.executable, "-m", "pytest", "tests/sc/test_live_timing.py", "-q", "-p", "no:cacheprovider"],
                           capture_output=True, text=True, cwd=ROOT)
        lates = [ln.split()[1] for ln in LOG.read_text().splitlines()[before:] if ln.startswith("late ")]
        result = [ln for ln in r.stdout.splitlines() if " passed" in ln or " failed" in ln][-1:]
        errors = [ln for ln in r.stdout.splitlines() if ln.startswith("E  ")][:2]
        passed += r.returncode == 0
        print(f"run {i}: {result[0] if result else r.returncode}  load average {load[0]:.1f} / {load[1]:.1f} / {load[2]:.1f}"
              f"  scsynth late bundles: {', '.join(f'{float(v) * 1000:.0f} ms' for v in lates) or 'none'}")
        for e in errors:
            print("   ", e)
    print(f"{passed} of {RUNS} runs passed")
    return passed == RUNS


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
