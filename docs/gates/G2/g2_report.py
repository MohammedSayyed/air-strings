"""G2 numbers from the live sessions: replays each recording through HandInput (deterministic, the same frames
and t the live adapter saw) and scores its edges against the guide's steps (<run>.steps.json, from g2_guide.py).

    .venv/bin/python docs/gates/G2/g2_report.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "td" / "python"), str(ROOT)]

from airstrings.config import DEFAULT as CONFIG  # noqa: E402
from airstrings.postures import metric_mode, raw_enter  # noqa: E402
from tools.replay_report import replay  # noqa: E402

LIVE, G2 = ROOT / "tests" / "fixtures" / "live", ROOT / "docs" / "gates" / "G2"
GRACE_S = 0.5  # an edge just after its step ends still belongs to it (reaction time)
ENTER_WITHIN_S = 0.3  # PRD G2 pose reliability: entered within 300 ms of making the pose


def load(run):
    frames = list(replay(LIVE / f"{run}.jsonl"))
    steps = json.loads((G2 / f"{run}.steps.json").read_text())
    edges = [(s.t, s.id, k, e, s.posture.posture.value) for states in frames for s in states
             for k, e in (("pinch", s.pinch.edge), ("pose", s.posture.edge)) if e]
    return frames, steps, edges


def within(edges, step, kind, edge, grace=GRACE_S):
    return [e for e in edges if e[2] == kind and e[3] == edge and step["t0"] <= e[0] <= step["t1"] + grace]


def session_01():
    frames, steps, edges = load("session_01")
    out = ["## session_01 (pinches, identity)"]
    for hand in ("LEFT", "RIGHT"):  # people drift off the cue rhythm, so count per block, per hand id
        blk = [s for s in steps if s.get("hand") == hand]
        cues = sum(s["kind"] == "pinch" for s in blk)
        ons = [e for e in edges if e[2] == "pinch" and e[3] == "on" and blk[0]["t0"] <= e[0] <= blk[-1]["t1"] + GRACE_S]
        by_id = {i: sum(e[1] == i for e in ons) for i in sorted({e[1] for e in ons})}
        out.append(f"- Pinch reliability, {hand} block: {cues} cued pinches; `on` edges per hand id {by_id}")
    no = [s for s in steps if s["kind"] == "no_pinch"]
    false = [e for s in no for e in within(edges, s, "pinch", "on", grace=0)]
    out.append(f"- False pinches in {sum(s['t1'] - s['t0'] for s in no):.0f} s of pointing, waving, plucking, fists: "
               f"{len(false)} `on` edges {[round(e[0], 2) for e in false]}")
    cross = [s for s in steps if s["kind"] in ("cross", "uncross")]
    t0, t1 = cross[0]["t0"], cross[-1]["t1"]
    seen = sorted({s.id for states in frames for s in states if t0 <= s.t <= t1})
    def left_id(t):  # the id whose palm is leftmost at the end of a step
        st = min((states for states in frames if states and states[0].t <= t), key=lambda ss: t - ss[0].t)
        return min(st, key=lambda s: s.palm[0]).id if len(st) == 2 else None
    lefts = [left_id(s["t1"]) for s in cross if s["kind"] == "uncross"]
    out.append(f"- Identity over 5 crossings: ids seen {seen}; leftmost id after each uncross {lefts}")
    return out, edges


def made_vs_entered(frames, edges, step, pose):
    """PRD G2: a pose is 'entered within 300 ms of making it'. Made = the first live frame in the step whose shape
    passes the strict enter rule (raw_enter, ignoring dwell and stillness). Returns (verdict, enter - made)."""
    made, first = None, True
    for states in frames:
        if states and step["t0"] <= states[0].t <= step["t1"]:
            for s in states:
                if s.stale:
                    continue
                if first and s.posture.posture.value == pose and s.posture.edge != "enter":
                    return "carried over", None  # already in the pose: the previous relax never exited it
                first = False
                if made is None and raw_enter(s.landmarks, metric_mode(s.landmarks, CONFIG), CONFIG).value == pose:
                    made = s.t
    if made is None:
        return "never made", None
    hit = [e[0] for e in edges if e[2] == "pose" and e[3] == "enter" and e[4] == pose and made <= e[0] <= step["t1"] + GRACE_S]
    return ("entered", hit[0] - made) if hit and hit[0] - made <= ENTER_WITHIN_S + 1e-6 else ("late", None)


def session_02(run="session_02_postures"):
    """Scores the pose blocks the run has (retest runs hold only the blocks that failed before)."""
    frames, steps, edges = load(run)
    out = [f"## {run} (poses)"]
    lat = []
    for hand in ("LEFT", "RIGHT"):
        for pose in ("OPEN", "FIST", "HORNS"):
            ps = [s for s in steps if s["kind"] == "pose" and s["hand"] == hand and s["pose"] == pose]
            if not ps:
                continue
            why = {"entered": 0, "late": 0, "carried over": 0, "never made": 0}
            for s in ps:
                verdict, dt = made_vs_entered(frames, edges, s, pose)
                why[verdict] += 1
                lat += [dt] if verdict == "entered" else []
            out.append(f"- {hand} {pose}: {why['entered']}/{len(ps)} entered within {ENTER_WITHIN_S * 1000:.0f} ms of "
                       f"making the pose; misses {({k: v for k, v in why.items() if k != 'entered' and v})}")
    if lat:
        lat.sort()
        out.append(f"- Enter time after the pose is made: median {lat[len(lat) // 2] * 1000:.0f} ms, "
                   f"max {lat[-1] * 1000:.0f} ms")
    no = [s for s in steps if s["kind"] == "no_pose"]
    false = [e for s in no for e in within(edges, s, "pose", "enter", grace=0)]
    if no:
        out.append(f"- False poses in {sum(s['t1'] - s['t0'] for s in no):.0f} s of plucking, drawing, hovering: "
               f"{len(false)} `enter` edges {[(round(e[0], 2), e[4]) for e in false]}")
    relax = [e for s in steps if s["kind"] == "relax" for e in within(edges, s, "pose", "enter", grace=0)]
    out.append(f"- (info) enters during 'relax' steps: {len(relax)}")
    return out, edges


if __name__ == "__main__":
    runs = [lambda: session_01()] + [lambda r=p.name[:-len(".steps.json")]: session_02(r)
                                     for p in sorted(G2.glob("session_02*.steps.json"))]
    for fn in runs:
        try:
            lines, edges = fn()
        except FileNotFoundError as e:
            lines, edges = [f"## not recorded yet ({e.filename})"], []
        print("\n".join(lines) + "\n")
