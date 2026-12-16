"""G2 performance from the live sessions and the TD replays.

TD fps: the adapter writes one recorded line per TD frame, stamped with absTime, while the camera and MediaPipe run,
so the gaps between lines are TD's frame times during the live sessions.
Adapter time: input/perf (adapter_ms, perf_counter around read -> HandInput -> tables) per frame, logged by
g2_replay.py while TD replayed the sessions (td_replay/*_adapter_ms.csv).

    .venv/bin/python docs/gates/G2/g2_perf.py > docs/gates/G2/perf.md
"""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LIVE, REPLAY = ROOT / "tests" / "fixtures" / "live", ROOT / "docs" / "gates" / "G2" / "td_replay"
FPS_MIN = 55.0  # PRD G2


def main():
    print("## TD frame rate during the live sessions (camera + MediaPipe on)\n")
    print("| session | frames | mean fps | frames slower than 1/55 s | p99 frame | longest frame |")
    print("|---|---|---|---|---|---|")
    for p in sorted(LIVE.glob("session_*.jsonl")):
        t = np.array([json.loads(line)["t"] for line in p.open() if line.strip().endswith("}")])
        dt = np.diff(t)
        print(f"| {p.stem} | {len(t)} | {(len(t) - 1) / (t[-1] - t[0]):.1f} | {np.mean(dt > 1 / FPS_MIN):.2%} | "
              f"{np.percentile(dt, 99) * 1000:.1f} ms | {dt.max() * 1000:.0f} ms |")
    print("\n## Adapter time per frame in TD (replays, hands present)\n")
    print("| replay | frames | mean | p99 | max |\n|---|---|---|---|---|")
    for p in sorted(REPLAY.glob("*_adapter_ms.csv")):
        ms = np.loadtxt(p, delimiter=",", skiprows=1)[:, 1]
        print(f"| {p.stem.replace('_adapter_ms', '')} | {len(ms)} | {ms.mean():.3f} ms | {np.percentile(ms, 99):.3f} ms | "
              f"{ms.max():.2f} ms |")


if __name__ == "__main__":
    main()
