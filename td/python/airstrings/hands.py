"""Raw MediaPipe hands → stable, smoothed hands with pinch and pose (Phase 2, brief §6 and §7).

Coordinates are frame widths in the mirrored image (x right, y down); landmarks are (21, 3)."""

from dataclasses import dataclass

import numpy as np

from airstrings.filters import OneEuro, PointFilter2D
from airstrings.postures import EPS, PostureDetector, finger_extension, hand_size, metric_mode

PALM_LANDMARKS = [0, 5, 9, 13, 17]


@dataclass(frozen=True)
class RawHand:
    label: str
    score: float
    landmarks: np.ndarray  # (21, 3) frame widths


@dataclass(frozen=True)
class HandState:
    id: int
    t: float
    landmarks: np.ndarray
    stale: bool
    pinch: object  # PinchState
    posture: object  # PostureState
    index_tip: tuple[float, float]
    thumb_tip: tuple[float, float]
    palm: tuple[float, float]
    speed: float  # W/s, filtered wrist speed
    label: str


@dataclass(frozen=True)
class PinchState:
    active: bool
    point: tuple[float, float]  # midpoint of the thumb and index tips
    ratio: float  # |lm4 − lm8| ÷ |lm0 − lm9|, x and y
    edge: str | None  # "on", "off" or None


class PinchDetector:
    """Hysteresis (on < PINCH_ON_RATIO, off > PINCH_OFF_RATIO) held PINCH_MIN_FRAMES frames; an "on" also
    needs the index extended ≥ PINCH_INDEX_EXT_MIN, so a fist never starts a pinch. Frozen while stale."""

    def __init__(self, config):
        self.config = config
        self._hands: dict[int, list] = {}  # id → [active, frames past the threshold, last state]

    def forget(self, hand_id: int):
        self._hands.pop(hand_id, None)

    def update(self, hand_id: int, landmarks, stale: bool, t: float) -> PinchState:
        c = self.config
        h = self._hands.setdefault(hand_id, [False, 0, None])
        if stale and h[2] is not None:
            return PinchState(h[0], h[2].point, h[2].ratio, None)
        lm = landmarks
        ratio = float(np.linalg.norm(lm[4, :2] - lm[8, :2]) / max(hand_size(lm), EPS))
        point = (float(lm[4, 0] + lm[8, 0]) / 2, float(lm[4, 1] + lm[8, 1]) / 2)
        if h[0]:
            past = ratio > c.pinch_off_ratio
        else:
            past = ratio < c.pinch_on_ratio and \
                finger_extension(lm, "index", metric_mode(lm, c), c) >= c.pinch_index_ext_min
        h[1] = h[1] + 1 if past else 0
        edge = None
        if h[1] >= c.pinch_min_frames:
            h[0], h[1] = not h[0], 0
            edge = "on" if h[0] else "off"
        h[2] = PinchState(h[0], point, ratio, edge)
        return h[2]


class _Track:
    def __init__(self, track_id, config):
        self.id, self.config = track_id, config
        self.filter = PointFilter2D(config)
        self.raw_wrist = self.landmarks = self.t = None
        self.speed, self.last_seen, self.label = 0.0, None, ""

    def see(self, hand: RawHand, t: float):
        c = self.config
        lm = self.filter(t, np.asarray(hand.landmarks, dtype=float))
        if self.landmarks is not None:
            dt = max(t - self.t, c.dt_min)  # a TD hitch or a repeated frame never spikes the speed
            v = float(np.linalg.norm(lm[0, :2] - self.landmarks[0, :2])) / dt
            self.speed += OneEuro._alpha(c.one_euro_d_cutoff, dt) * (v - self.speed)
        self.landmarks, self.t, self.last_seen = lm, t, t
        self.raw_wrist, self.label = np.asarray(hand.landmarks[0, :2], dtype=float), hand.label


class HandInput:
    def __init__(self, config):
        self.config = config
        self._tracks: list[_Track] = []
        self._next_id = 1
        self._pinch = PinchDetector(config)
        self._posture = PostureDetector(config)

    def update(self, raw: list[RawHand], t: float) -> list[HandState]:
        c = self.config
        hands = sorted(raw, key=lambda h: -h.score)
        pairs = sorted((float(np.linalg.norm(tr.raw_wrist - h.landmarks[0, :2])), i, j)
                       for i, tr in enumerate(self._tracks) for j, h in enumerate(hands))
        used_tracks, used_hands = set(), set()
        for d, i, j in pairs:  # greedy nearest wrist: ids follow positions, never labels
            if d > c.hand_match_max_dist:
                break
            if i not in used_tracks and j not in used_hands:
                self._tracks[i].see(hands[j], t)
                used_tracks.add(i); used_hands.add(j)
        for j, h in enumerate(hands):
            if j not in used_hands and len(self._tracks) < c.max_hands:
                tr = _Track(self._next_id, c); self._next_id += 1
                tr.see(h, t)
                self._tracks.append(tr)
        lost_s = c.hand_lost_ms / 1000
        for tr in self._tracks:
            if t - tr.last_seen > lost_s:
                self._pinch.forget(tr.id)
                self._posture.forget(tr.id)
        self._tracks = [tr for tr in self._tracks if t - tr.last_seen <= lost_s]
        return [self._state(tr, t) for tr in sorted(self._tracks, key=lambda tr: tr.id)]

    def _state(self, tr: _Track, t: float) -> HandState:
        lm, stale = tr.landmarks, tr.last_seen != t
        speed = 0.0 if stale else tr.speed
        return HandState(
            id=tr.id, t=t, landmarks=lm, stale=stale, pinch=self._pinch.update(tr.id, lm, stale, t),
            posture=self._posture.update(tr.id, lm, stale, speed, t),
            index_tip=(float(lm[8, 0]), float(lm[8, 1])), thumb_tip=(float(lm[4, 0]), float(lm[4, 1])),
            palm=tuple(float(v) for v in lm[PALM_LANDMARKS, :2].mean(axis=0)),
            speed=speed, label=tr.label)
