"""G2 what-ifs on the recorded sessions, for the Questions for COBRA: the same frames replayed through HandInput with
one Config value changed. Nothing here changes Config.

    .venv/bin/python docs/gates/G2/g2_sims.py > docs/gates/G2/sims.txt
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "td" / "python"), str(ROOT)]

from airstrings.config import DEFAULT  # noqa: E402
from tools.replay_report import edges, replay  # noqa: E402

LIVE, G2 = ROOT / "tests" / "fixtures" / "live", ROOT / "docs" / "gates" / "G2"
GRACE_S = 0.5


def steps(run):
    return json.loads((G2 / f"{run}.steps.json").read_text())


def pinch_guard():
    print("## PINCH_INDEX_EXT_MIN (default 0.45, tune range 0.40-0.60)\n")
    st = steps("session_01")
    for x in (0.45, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80):
        ons = [e for e in edges(LIVE / "session_01.jsonl", replace(DEFAULT, pinch_index_ext_min=x))
               if e[2] == "pinch" and e[3] == "on"]
        got = []
        for hand in ("LEFT", "RIGHT"):
            cues = [s for s in st if s.get("hand") == hand and s["kind"] == "pinch"]
            # a cue counts when an `on` edge lands in its pinch step or the release step after it
            hit = sum(any(s["t0"] <= e[0] <= st[st.index(s) + 1]["t1"] + GRACE_S for e in ons) for s in cues)
            got.append(f"{hand} {hit}/{len(cues)}")
        false = sum(1 for s in st if s["kind"] == "no_pinch" for e in ons if s["t0"] <= e[0] <= s["t1"])
        print(f"- {x:.2f}: session_01 cued pinches {', '.join(got)}; false pinches in the no-pinch 30 s: {false}")
    for run in ("session_02_postures", "session_02_retest"):
        st = steps(run)
        for x in (0.45, 0.75):
            ons = [e for e in edges(LIVE / f"{run}.jsonl", replace(DEFAULT, pinch_index_ext_min=x))
                   if e[2] == "pinch" and e[3] == "on"]
            by = {}
            for e in ons:
                s = next((s for s in st if s["t0"] <= e[0] <= s["t1"]), None)
                k = (s["kind"] + (" " + s["pose"] if "pose" in s else "")) if s else "between steps"
                by[k] = by.get(k, 0) + 1
            print(f"- {x:.2f}: {run} (no pinches were asked for) `on` edges {len(ons)}: {dict(sorted(by.items()))}")


def identity():
    print("\n## HAND_LOST_MS x HAND_MATCH_MAX_DIST on session_01's 5 crossings (defaults 150 ms, 0.15 W)\n")
    st = steps("session_01")
    cs = [s for s in st if s["kind"] in ("cross", "uncross")]
    for ms in (150, 200, 250, 300):
        for dist in (0.15, 0.25):
            frames = list(replay(LIVE / "session_01.jsonl", replace(DEFAULT, hand_lost_ms=ms, hand_match_max_dist=dist)))

            def left_id(t):
                ss = min((f for f in frames if f and f[0].t <= t), key=lambda f: t - f[0].t)
                return min(ss, key=lambda s: s.palm[0]).id if len(ss) == 2 else None
            ids = sorted({s.id for f in frames for s in f if cs[0]["t0"] <= s.t <= cs[-1]["t1"]})
            print(f"- {ms} ms, {dist}: ids during the crossings {ids}; leftmost id before {left_id(cs[0]['t0'])}, "
                  f"after each uncross {[left_id(s['t1']) for s in cs if s['kind'] == 'uncross']}")


if __name__ == "__main__":
    pinch_guard()
    identity()
