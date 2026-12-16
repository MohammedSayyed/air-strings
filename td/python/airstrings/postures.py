"""Hand pose metrics and the pose detector (Phase 2, brief §6, Appendix C.7, REF-D10).

Formulas ported from reference/spike_analysis/handmodel.py. Extension: 0 = fully curled … 1 = straight."""

from dataclasses import dataclass, replace
from enum import Enum

import numpy as np

from airstrings.config import DEFAULT

FINGERS = ("index", "middle", "ring", "pinky")
IDX = {"index": (5, 6, 7, 8), "middle": (9, 10, 11, 12), "ring": (13, 14, 15, 16), "pinky": (17, 18, 19, 20)}
EPS = 1e-9
TIME_EPS = 1e-9  # s; 6 frames at 60 Hz sum to 0.09999… and must count as 0.10


def hand_size(lm) -> float:
    """|wrist − middle MCP| in x, y."""
    return float(np.linalg.norm(lm[9, :2] - lm[0, :2]))


def metric_mode(lm, config) -> str:
    if config.posture_metric in ("3d", "2d"):
        return config.posture_metric
    return "3d" if np.any(lm[:, 2] != 0) else "2d"


def finger_extension(lm, finger, mode, config=DEFAULT) -> float:
    """3d: |tip − MCP| ÷ chain length MCP-PIP-DIP-TIP (x, y, z).
    2d: (|tip − wrist| ÷ hand size) ÷ NOMINAL_REACH[finger], capped at 1."""
    i0, i1, i2, i3 = IDX[finger]
    if mode == "3d":
        chain = sum(np.linalg.norm(lm[b] - lm[a]) for a, b in ((i0, i1), (i1, i2), (i2, i3)))
        return float(np.linalg.norm(lm[i3] - lm[i0]) / max(chain, EPS))
    reach = np.linalg.norm(lm[i3, :2] - lm[0, :2]) / max(hand_size(lm), EPS)
    return float(min(1.0, reach / dict(config.nominal_reach)[finger]))


class Posture(Enum):
    NONE = "NONE"
    OPEN = "OPEN"
    FIST = "FIST"
    HORNS = "HORNS"


def thumb_out(lm) -> float:
    """|thumb tip − index MCP| ÷ hand size."""
    return float(np.linalg.norm(lm[4, :2] - lm[5, :2]) / max(hand_size(lm), EPS))


def palm_area(lm) -> float:
    """Area of triangle (wrist, index MCP, pinky MCP) ÷ hand size²; side-on palms read small."""
    a, b, c = lm[0, :2], lm[5, :2], lm[17, :2]
    cross = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    return float(0.5 * abs(cross) / max(hand_size(lm), EPS) ** 2)


def spread_deg(lm) -> float:
    """Angle between the index (MCP → tip) and the pinky (MCP → tip), in the image plane."""
    u, v = lm[8, :2] - lm[5, :2], lm[20, :2] - lm[17, :2]
    cos = u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + EPS)
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))


def _extensions(lm, mode, config):
    return {f: finger_extension(lm, f, mode, config) for f in FINGERS}


def raw_enter(lm, mode, config) -> Posture:
    """The strict enter rules (Appendix C.7)."""
    c, e = config, _extensions(lm, mode, config)
    if (all(v >= c.open_ext_min for v in e.values()) and thumb_out(lm) >= c.thumb_out_min
            and palm_area(lm) >= c.palm_area_min and spread_deg(lm) >= c.spread_min_deg):
        return Posture.OPEN
    if all(v <= c.curl_max for v in e.values()):
        return Posture.FIST
    if min(e["index"], e["pinky"]) >= c.ext_min and max(e["middle"], e["ring"]) <= c.curl_max:
        return Posture.HORNS
    return Posture.NONE


def raw_stay(posture, lm, mode, config) -> bool:
    """The lenient stay rules (Appendix C.7)."""
    c, e = config, _extensions(lm, mode, config)
    if posture == Posture.OPEN:
        return all(v > c.curl_max for v in e.values()) and palm_area(lm) >= c.open_stay_palm_area
    if posture == Posture.FIST:
        return sum(v >= c.fist_stay_ext_max for v in e.values()) <= 1
    if posture == Posture.HORNS:
        return min(e["index"], e["pinky"]) >= c.horns_stay_ext_min and max(e["middle"], e["ring"]) <= c.horns_stay_curl_max
    return False


@dataclass(frozen=True)
class PostureState:
    posture: Posture
    edge: str | None  # "enter", "exit" or None
    since: float  # t of the last enter or exit


@dataclass
class _Track:
    state: PostureState
    pending: Posture = Posture.NONE
    pending_since: float = 0.0
    out_since: float | None = None


class PostureDetector:
    """Enter after raw_enter held POSTURE_ENTER_S with the wrist ≤ POSTURE_STILL_SPEED the whole time;
    exit after raw_stay is false for POSTURE_EXIT_S. Frozen while the hand is stale."""

    def __init__(self, config):
        self.config = config
        self._hands: dict[int, _Track] = {}

    def forget(self, hand_id: int):
        self._hands.pop(hand_id, None)

    def update(self, hand_id: int, lm, stale: bool, speed: float, t: float) -> PostureState:
        c = self.config
        h = self._hands.setdefault(hand_id, _Track(PostureState(Posture.NONE, None, t)))
        if stale:
            h.state = replace(h.state, edge=None)
            return h.state
        mode, held = metric_mode(lm, c), h.state.posture
        if held == Posture.NONE:
            cand = raw_enter(lm, mode, c) if speed <= c.posture_still_speed else Posture.NONE
            if cand == Posture.NONE or cand != h.pending:
                h.pending, h.pending_since = cand, t
            if cand != Posture.NONE and t - h.pending_since >= c.posture_enter_s - TIME_EPS:
                h.state, h.pending = PostureState(cand, "enter", t), Posture.NONE
                return h.state
        elif raw_stay(held, lm, mode, c):
            h.out_since = None
        else:
            h.out_since = t if h.out_since is None else h.out_since
            if t - h.out_since >= c.posture_exit_s - TIME_EPS:
                h.state, h.out_since = PostureState(Posture.NONE, "exit", t), None
                return h.state
        h.state = replace(h.state, edge=None)
        return h.state
