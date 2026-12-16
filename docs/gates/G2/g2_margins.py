"""G2 real-hand margins: where COBRA's live measurements sit against every C.7 enter threshold.

For each cued pose, the frames from 0.5 s after the cue to its end (the pose is being held); for no_pose, each
20 s block. Prints p5 / p50 / p95 of the measurement each rule reads, with the threshold and the share of frames
on the right side of it.

    .venv/bin/python docs/gates/G2/g2_margins.py session_02_retest [session_02_postures ...]
"""
import sys

import numpy as np

from g2_report import CONFIG as C, load
from airstrings.postures import FINGERS, finger_extension, metric_mode, palm_area, spread_deg, thumb_out

SETTLE_S = 0.5  # skip the reach into the pose


def measures(lm):
    mode = metric_mode(lm, C)
    e = {f: finger_extension(lm, f, mode, C) for f in FINGERS}
    return {"min4": min(e.values()), "max4": max(e.values()), "idx_pky_min": min(e["index"], e["pinky"]),
            "mid_ring_max": max(e["middle"], e["ring"]), "thumb_out": thumb_out(lm), "palm_area": palm_area(lm),
            "spread_deg": spread_deg(lm)}


# rule: (measure, threshold, '>=' or '<=')
RULES = {
    "OPEN": [("min4", C.open_ext_min, ">="), ("thumb_out", C.thumb_out_min, ">="),
             ("palm_area", C.palm_area_min, ">="), ("spread_deg", C.spread_min_deg, ">=")],
    "FIST": [("max4", C.curl_max, "<=")],
    "HORNS": [("idx_pky_min", C.ext_min, ">="), ("mid_ring_max", C.curl_max, "<=")],
}


def frames_in(frames, steps, keep):
    out = []
    for s in steps:
        if not keep(s):
            continue
        t0 = s["t0"] + (SETTLE_S if s["kind"] == "pose" else 0.0)
        out += [measures(h.landmarks) for st in frames if st and t0 <= st[0].t <= s["t1"] for h in st if not h.stale]
    return out


def table(name, ms, rules):
    """p5, p50, p95 of each rule's measurement and the share of frames on the enter side of its threshold."""
    lines = []
    for key, thr, op in rules:
        v = np.array([m[key] for m in ms])
        ok = (v >= thr) if op == ">=" else (v <= thr)
        p5, p50, p95 = np.percentile(v, [5, 50, 95])
        lines.append(f"| {name} | {key} {op} {thr:g} | {len(v)} | {p5:.2f} | {p50:.2f} | {p95:.2f} | {ok.mean():.0%} |")
    return lines


def main(runs):
    for run in runs:
        frames, steps, _ = load(run)
        print(f"## {run}\n")
        print("Deliberate poses: share = frames on the enter side of the rule (want ~100 %).\n")
        print("| pose | rule | frames | p5 | p50 | p95 | share |\n|---|---|---|---|---|---|---|")
        for hand in ("LEFT", "RIGHT"):
            for pose, rules in RULES.items():
                ms = frames_in(frames, steps, lambda s: s["kind"] == "pose" and s["hand"] == hand and s["pose"] == pose)
                if ms:
                    print("\n".join(table(f"{hand} {pose}", ms, rules)))
        nos = [s for s in steps if s["kind"] == "no_pose"]
        if nos:
            print("\nNo-pose blocks: share = frames that pass the OPEN enter rule's part (want ~0 %; all four together "
                  "is what enters).\n")
            print("| block | rule | frames | p5 | p50 | p95 | share |\n|---|---|---|---|---|---|---|")
            for s in nos:
                ms = frames_in(frames, [s], lambda _: True)
                label = s["text"].split(". ")[1].split(" ")[0].rstrip(",")
                print("\n".join(table(label, ms, RULES["OPEN"])))
                every = np.mean([all((m[k] >= t) for k, t, _ in RULES["OPEN"]) for m in ms])
                print(f"| {label} | all four OPEN rules | {len(ms)} | | | | {every:.0%} |")
        print()


if __name__ == "__main__":
    main(sys.argv[1:] or ["session_02_retest"])
