import numpy as np

from airstrings.config import DEFAULT
from airstrings.hands import HandInput, RawHand
from tests.fixtures.handgen import POSES, posed_hand, sequence

FPS = 60


def run(seq, hi=None):
    hi = hi or HandInput(DEFAULT)
    return hi, [hi.update(raw, t) for t, raw in seq]


def two_moving_hands(n, labels_at=lambda k: ("Left", "Right")):
    out = []
    for k in range(n):
        dx = 0.1 * np.sin(k / FPS * 2)
        a, b = posed_hand("relaxed", (0.25 + dx, 0.4)), posed_hand("relaxed", (0.75 - dx, 0.4))
        la, lb = labels_at(k)
        out.append((k / FPS, [RawHand(la, 0.9, a), RawHand(lb, 0.9, b)]))
    return out


def id_by_side(states):
    return {("L" if s.palm[0] < 0.5 else "R"): s.id for s in states}


def test_stable_ids_across_frames():
    _, frames = run(two_moving_hands(120))
    assert all(id_by_side(f) == {"L": 1, "R": 2} for f in frames)


def test_identity_swap_keeps_stable_ids():
    swap = lambda k: ("Left", "Right") if k < 30 else ("Right", "Left")
    _, frames = run(two_moving_hands(120, swap))
    assert all(id_by_side(f) == {"L": 1, "R": 2} for f in frames)


def test_hand_dropout_holds_for_hand_lost_ms():
    lm = posed_hand("relaxed")
    hi, frames = run(sequence([[lm]] * 30))
    last = frames[-1][0].landmarks.copy()
    t = 29 / FPS
    for k in range(1, 7):                                   # missing 100 ms → still there, stale, frozen
        s = hi.update([], t + k / FPS)
        assert len(s) == 1 and s[0].stale and np.array_equal(s[0].landmarks, last)
    assert not hi.update([RawHand("Left", 0.9, lm)], t + 7 / FPS)[0].stale   # back in time: same id, fresh
    t += 7 / FPS
    for k in range(1, 13):                                  # missing 200 ms → gone
        s = hi.update([], t + k / FPS)
    assert s == []
    assert [h.id for h in hi.update([RawHand("Left", 0.9, lm)], t + 13 / FPS)] == [2]


def test_third_hand_ignored():
    hi, _ = run(two_moving_hands(10))
    a, b = posed_hand("relaxed", (0.25, 0.4)), posed_hand("relaxed", (0.75, 0.4))
    c = posed_hand("relaxed", (0.5, 0.15))
    s = hi.update([RawHand("Left", 0.95, c), RawHand("Left", 0.9, a), RawHand("Right", 0.9, b)], 10 / FPS)
    assert sorted(h.id for h in s) == [1, 2]


def test_coordinates_in_frame_widths():
    for pose in POSES:
        lm = posed_hand(pose, (0.5, 0.3), 0.12)
        s = HandInput(DEFAULT).update([RawHand("Left", 0.9, lm)], 0.0)[0]
        assert s.landmarks.shape == (21, 3)
        assert (s.landmarks[:, 0] >= 0).all() and (s.landmarks[:, 0] <= 1).all()
        assert (s.landmarks[:, 1] >= 0).all() and (s.landmarks[:, 1] <= DEFAULT.frame_aspect).all()
        assert np.allclose(s.landmarks[:, 2], lm[:, 2]) and lm[:, 2].any()


def test_palm_and_speed():
    frames = [[posed_hand("relaxed", (0.1 + 0.02 * k, 0.3))] for k in range(40)]
    _, out = run(sequence(frames))
    s = out[-1][0]
    assert np.allclose(s.palm, s.landmarks[[0, 5, 9, 13, 17], :2].mean(axis=0))
    assert np.allclose(s.index_tip, s.landmarks[8, :2]) and np.allclose(s.thumb_tip, s.landmarks[4, :2])
    assert abs(s.speed - 1.2) <= 0.1


def test_speed_steady_with_repeated_frames():               # 30 Hz results, each repeated on two 60 Hz TD frames
    hi = HandInput(DEFAULT); speeds = []
    for k in range(120):
        x = 0.3 + 0.6 * (k // 2) / 30                       # true speed 0.6 W/s
        s = hi.update([RawHand("Right", 0.9, posed_hand("relaxed", (x, 0.3)))], k / FPS)
        speeds.append(s[0].speed)
    assert all(0.45 <= v <= 0.75 for v in speeds[60:])
