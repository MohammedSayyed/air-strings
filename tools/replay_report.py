"""Replay a hand session (JSONL) through HandInput: print every pinch and pose edge, and optionally write
per-frame extensions and poses to CSV (G2 evidence: posture_extensions.csv).

    python tools/replay_report.py tests/fixtures/live/session_02_postures.jsonl --csv docs/gates/G2/posture_extensions.csv
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "td" / "python"))

from airstrings.config import DEFAULT  # noqa: E402
from airstrings.hands import HandInput  # noqa: E402
from airstrings.postures import FINGERS, finger_extension, metric_mode, palm_area, spread_deg, thumb_out  # noqa: E402
from airstrings.recording import HandReplay  # noqa: E402

COLUMNS = ["t", "id", "stale", "posture", "pinch_active", "pinch_ratio", *(f"ext_{f}" for f in FINGERS),
           "thumb_out", "palm_area", "spread_deg", "speed", "mode"]


def replay(path, config=DEFAULT):
    """Yields every frame's list[HandState], fed with the recorded t (deterministic)."""
    hi = HandInput(config)
    for t, raw in HandReplay(path).frames():
        yield hi.update(raw, t)


def edges(path, config=DEFAULT) -> list[tuple]:
    """(t, id, kind, edge, posture) for every pinch and pose edge, in order."""
    out = []
    for states in replay(path, config):
        for s in states:
            if s.pinch.edge:
                out.append((s.t, s.id, "pinch", s.pinch.edge, s.posture.posture.value))
            if s.posture.edge:
                out.append((s.t, s.id, "pose", s.posture.edge, s.posture.posture.value))
    return out


def row(s, config=DEFAULT) -> list:
    lm, mode = s.landmarks, metric_mode(s.landmarks, config)
    return [round(s.t, 6), s.id, int(s.stale), s.posture.posture.value, int(s.pinch.active), round(s.pinch.ratio, 4),
            *(round(finger_extension(lm, f, mode, config), 4) for f in FINGERS),
            round(thumb_out(lm), 4), round(palm_area(lm), 4), round(spread_deg(lm), 2), round(s.speed, 4), mode]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session")
    ap.add_argument("--csv", help="write per-frame extensions and poses here")
    args = ap.parse_args(argv)
    ev = edges(args.session)
    for e in ev:
        print(f"{e[0]:.4f} id={e[1]} {e[2]} {e[3]} {e[4]}")
    print("counts:", dict(Counter((e[2], e[3]) for e in ev)))
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            for states in replay(args.session):
                w.writerows(row(s) for s in states)


if __name__ == "__main__":
    main()
