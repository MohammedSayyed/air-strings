import numpy as np
import pytest

from airstrings.config import DEFAULT
from airstrings.hands import HandInput, RawHand
from airstrings.postures import (FINGERS, Posture, PostureDetector, finger_extension, raw_enter, spread_deg)
from tests.fixtures.handgen import jitter, posed_hand

VIEWS = [(0, 0), (35, 0), (-35, 0), (0, 30), (0, -25), (-35, 20)]          # (yaw, pitch) as in REF-D10
EXPECT = {"open": Posture.OPEN, "fist": Posture.FIST, "horns": Posture.HORNS, "point": Posture.NONE, "pinch": Posture.NONE, "relaxed": Posture.NONE}
FPS = 60


def feed(frames, det=None, speed=0.0, stale=False, k0=0):
    """frames: landmark arrays, one per 60 Hz frame from frame k0. Returns the detector and the states."""
    det = det or PostureDetector(DEFAULT)
    return det, [det.update(1, lm, stale, speed, (k0 + k) / FPS) for k, lm in enumerate(frames)]


def edges(states):
    return [(k, s.edge) for k, s in enumerate(states) if s.edge]


@pytest.mark.parametrize("pose", list(EXPECT))
@pytest.mark.parametrize("z", [True, False])
def test_postures_recognised_across_views(pose, z):
    for yaw, pitch in VIEWS:
        lm = posed_hand(pose, (0.5, 0.3), 0.12, yaw=yaw, pitch=pitch, z=z)
        assert raw_enter(lm, "3d" if z else "2d", DEFAULT) == EXPECT[pose]


def test_extension_values_match_the_model():                       # numbers printed on REF-D10
    lm = posed_hand("fist", (0.5, 0.3), 0.12)
    assert all(0.30 <= finger_extension(lm, f, "3d") <= 0.45 for f in FINGERS)
    lm = posed_hand("open", (0.5, 0.3), 0.12)
    assert all(finger_extension(lm, f, "3d") >= 0.99 for f in FINGERS) and spread_deg(lm) >= 33


@pytest.mark.parametrize("z", [True, False])
@pytest.mark.parametrize("yaw,pitch", VIEWS)
def test_relaxed_hand_never_enters(yaw, pitch, z):                 # 3 s still → no enter edge
    _, out = feed([posed_hand("relaxed", yaw=yaw, pitch=pitch, z=z)] * 180)
    assert edges(out) == []


def test_enter_needs_dwell_and_stillness():
    o, r = posed_hand("open"), posed_hand("relaxed")
    _, out = feed([o] * 4 + [r] * 10)                               # 50–67 ms of OPEN
    assert edges(out) == [] and out[-1].posture == Posture.NONE
    _, out = feed([o] * 8)                                          # 117 ms
    assert edges(out) == [(6, "enter")] and out[-1].posture == Posture.OPEN
    _, out = feed([o] * 18, speed=1.5)                              # 300 ms, moving
    assert edges(out) == []


def test_stay_is_lenient():
    det, out = feed([posed_hand("open")] * 10)
    assert out[-1].posture == Posture.OPEN
    _, out = feed([posed_hand("relaxed")] * 30, det, k0=10)         # fingers relax: still OPEN
    assert edges(out) == [] and out[-1].posture == Posture.OPEN
    _, out = feed([posed_hand("point")] * 12, det, k0=40)           # three fingers curl: exit after 100 ms
    assert [e for _, e in edges(out)] == ["exit"] and edges(out)[0][0] in (5, 6, 7)


def test_exit_needs_100ms():                                        # a 2-frame dropout of the pose → no exit
    det, _ = feed([posed_hand("open")] * 10)
    _, out = feed([posed_hand("fist")] * 2 + [posed_hand("open")] * 20, det, k0=10)
    assert edges(out) == [] and out[-1].posture == Posture.OPEN


def test_stale_hand_freezes_posture():                              # frozen landmarks look like a fist → still OPEN
    det, _ = feed([posed_hand("open")] * 10)
    _, out = feed([posed_hand("fist")] * 6, det, stale=True, k0=10)
    assert edges(out) == [] and all(s.posture == Posture.OPEN for s in out)


def _open_at_threshold():
    o, r = posed_hand("open"), posed_hand("relaxed")
    lo, hi = 0.0, 1.0
    for _ in range(40):                                             # bisect the open→relaxed blend
        a = (lo + hi) / 2
        m = min(finger_extension((1 - a) * o + a * r, f, "3d") for f in FINGERS)
        lo, hi = (a, hi) if m > DEFAULT.open_ext_min else (lo, a)
    lm = (1 - a) * o + a * r
    assert abs(min(finger_extension(lm, f, "3d") for f in FINGERS) - DEFAULT.open_ext_min) <= 0.005
    return lm


def test_no_posture_flicker_with_jitter():
    lm, rng = _open_at_threshold(), np.random.default_rng(4)
    _, out = feed([jitter(lm, 0.03 * 0.12, rng) for _ in range(180)])
    assert len(edges(out)) <= 1


def test_fast_plucking_motion_never_enters():                       # a fist-like phase longer than the dwell, at 2 W/s
    hi, ev = HandInput(DEFAULT), []
    for k in range(27):
        pose = "fist" if 18 <= k <= 25 else "point"                 # motion starts 0.3 s before the fist frames
        s = hi.update([RawHand("Right", 0.9, posed_hand(pose, (0.05 + 2.0 * k / FPS, 0.3)))], k / FPS)
        ev += [s[0].posture.edge] if s[0].posture.edge else []
    assert ev == []


def test_dropped_hand_forgets_pinch_and_pose():
    hi = HandInput(DEFAULT)
    for k in range(12):
        s = hi.update([RawHand("Left", 0.9, posed_hand("fist"))], k / FPS)
    assert s[0].posture.posture == Posture.FIST and not s[0].pinch.active
    for k in range(12, 30):                                         # camera off: 300 ms of no hands
        s = hi.update([], k / FPS)
    assert s == []
    s = hi.update([RawHand("Left", 0.9, posed_hand("open"))], 30 / FPS)
    assert s[0].id == 2 and s[0].posture.posture == Posture.NONE and s[0].posture.edge is None
