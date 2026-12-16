import numpy as np
import pytest

from airstrings.config import DEFAULT
from airstrings.hands import HandInput, PinchDetector, RawHand
from airstrings.postures import FINGERS, finger_extension
from tests.fixtures.handgen import pinch_hand, posed_hand

VIEWS = [(0, 0), (35, 0), (-35, 0), (0, 30), (0, -25), (-35, 20)]  # (yaw, pitch) as in REF-D10


def feed(frames, det=None, stale=False):
    det = det or PinchDetector(DEFAULT)
    return det, [det.update(1, lm, stale, k / 60) for k, lm in enumerate(frames)]


def edges(states):
    return [(k, s.edge) for k, s in enumerate(states) if s.edge]


def test_pinch_on_off_hysteresis():
    ratios = list(np.arange(0.6, 0.1, -0.01)) + list(np.arange(0.1, 0.6, 0.01))
    _, out = feed([pinch_hand((0.5, 0.3), 0.12, r) for r in ratios])
    ev = edges(out)
    assert [e for _, e in ev] == ["on", "off"]
    (k_on, _), (k_off, _) = ev
    assert ratios[k_on] < 0.25 and ratios[k_on - 1] < 0.25
    assert ratios[k_off] > 0.40 and ratios[k_off - 1] > 0.40


def test_pinch_needs_min_frames():
    ratios = [0.5] * 5 + [0.2] + [0.5] * 5
    _, out = feed([pinch_hand((0.5, 0.3), 0.12, r) for r in ratios])
    assert edges(out) == []


def test_pinch_point_is_midpoint():
    lm = pinch_hand((0.5, 0.3), 0.12, 0.1)
    s = PinchDetector(DEFAULT).update(1, lm, False, 0.0)
    assert np.allclose(s.point, (lm[4, :2] + lm[8, :2]) / 2, atol=1e-9)


def test_pinch_ratio_scale_invariant():
    a = PinchDetector(DEFAULT).update(1, posed_hand("pinch", (0.5, 0.3), 0.08), False, 0.0).ratio
    b = PinchDetector(DEFAULT).update(1, posed_hand("pinch", (0.5, 0.3), 0.16), False, 0.0).ratio
    assert abs(a - b) <= 0.02 * b


def test_no_pinch_flicker_with_jitter():
    rng = np.random.default_rng(3)
    _, out = feed([pinch_hand((0.5, 0.3), 0.12, 0.30 + rng.normal(0, 0.03)) for _ in range(180)])
    assert len(edges(out)) <= 1


def test_stale_hand_keeps_pinch_state():
    det, out = feed([pinch_hand((0.5, 0.3), 0.12, 0.1)] * 5)
    assert out[-1].active
    for k in range(6):                                              # 100 ms stale, landmarks now look open
        s = det.update(1, posed_hand("open"), True, (5 + k) / 60)
        assert s.active and s.edge is None


@pytest.mark.parametrize("z", [True, False])
@pytest.mark.parametrize("yaw,pitch", VIEWS)
def test_fist_is_not_a_pinch(yaw, pitch, z):
    lm = posed_hand("fist", (0.5, 0.3), 0.12, yaw=yaw, pitch=pitch, z=z)
    _, out = feed([lm] * 60)
    assert edges(out) == []


def test_fist_guard_is_what_blocks():                               # some fist views are below the on ratio
    ratios = [PinchDetector(DEFAULT).update(1, posed_hand("fist", yaw=y, pitch=p), False, 0).ratio for y, p in VIEWS]
    assert min(ratios) < DEFAULT.pinch_on_ratio


def test_pinch_still_works_without_z():
    _, out = feed([posed_hand("pinch", z=False)] * 10)
    assert [e for _, e in edges(out)] == ["on"]


def test_degenerate_hand_is_finite():                               # wrist on the middle MCP
    lm = posed_hand("pinch"); lm[9] = lm[0]
    s = PinchDetector(DEFAULT).update(1, lm, False, 0.0)
    assert np.isfinite(s.ratio) and all(np.isfinite(finger_extension(lm, f, m)) for f in FINGERS for m in ("3d", "2d"))


def test_hand_input_reports_pinch():
    hi = HandInput(DEFAULT)
    out = [hi.update([RawHand("Left", 0.9, posed_hand("pinch"))], k / 60) for k in range(5)]
    assert out[-1][0].pinch.active and [s[0].pinch.edge for s in out].count("on") == 1
