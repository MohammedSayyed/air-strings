import json
from pathlib import Path

import numpy as np

from airstrings.config import DEFAULT
from airstrings.td_adapter import parse_hands

NO_HANDS = ('{"gestureResults": {"gestures": [], "landmarks": [], "worldLandmarks": [], "handedness": [], '
            '"handednesses": []}, "resolution": {"width": 1280, "height": 720}}')   # input/no_hands, verbatim


def mediapipe_text(hands):
    """MediaPipe Tasks GestureRecognizerResult as the plugin writes it: normalised x, y (y down), z."""
    return json.dumps({"gestureResults": {
        "landmarks": [[{"x": x, "y": y, "z": z} for x, y, z in lm] for lm, _, _ in hands],
        "handedness": [[{"score": s, "index": 0, "categoryName": lab, "displayName": lab}] for _, lab, s in hands]},
        "resolution": {"width": 1280, "height": 720}})


def test_parse_hands_converts_to_frame_widths():
    lm = np.random.default_rng(7).random((21, 3)) * [1, 1, 0.1]
    [h] = parse_hands(mediapipe_text([(lm, "Right", 0.97)]), DEFAULT)
    assert h.label == "Right" and h.score == 0.97 and h.landmarks.shape == (21, 3)
    assert np.allclose(h.landmarks[:, 0], lm[:, 0])                              # x as is
    assert np.allclose(h.landmarks[:, 1], lm[:, 1] * DEFAULT.frame_aspect)       # y × FRAME_ASPECT, still down
    assert np.allclose(h.landmarks[:, 2], lm[:, 2])                              # z already width-normalised


def test_parse_hands_empty_inputs():
    assert parse_hands(NO_HANDS, DEFAULT) == [] and parse_hands("", DEFAULT) == []


def test_parse_hands_sample():                                # one live result from the plugin (camera on, COBRA's hand)
    text = (Path(__file__).parent / "fixtures" / "mediapipe_hands_sample.json").read_text()
    hands = parse_hands(text, DEFAULT)
    assert len(hands) == len(json.loads(text)["gestureResults"]["landmarks"]) >= 1
    for h in hands:
        assert h.landmarks.shape == (21, 3) and h.label in ("Left", "Right")
        assert (0 <= h.landmarks[:, 0]).all() and (h.landmarks[:, 0] <= 1).all()
        assert (0 <= h.landmarks[:, 1]).all() and (h.landmarks[:, 1] <= DEFAULT.frame_aspect).all()
        assert h.landmarks[:, 2].any()                         # the plugin gives z


def _states(pose, pinch=False):
    from airstrings.hands import HandInput, RawHand
    from tests.fixtures.handgen import pinch_hand, posed_hand
    hi, lm = HandInput(DEFAULT), (pinch_hand((0.5, 0.3), 0.12, 0.1) if pinch else posed_hand(pose))
    for k in range(10):
        s = hi.update([RawHand("Left", 0.9, lm)], k / 60)
    return s


def test_overlay_rows_idle_hand():
    from airstrings.td_adapter import BONES, RING_SEGMENTS, overlay_rows
    s = _states("relaxed")
    rows = overlay_rows(s, DEFAULT)
    segs, discs = rows["segments"], rows["discs"]
    assert len(segs) == len(BONES) + 2 * RING_SEGMENTS and len(discs) == 21    # bones + 2 tip rings, no palm ring
    lm = s[0].landmarks
    tx, ty = discs[0][0], discs[0][1]
    assert np.isclose(tx, lm[0, 0]) and np.isclose(ty, DEFAULT.frame_aspect - lm[0, 1])   # drawn y up
    px = 1 / 1280
    assert np.isclose(segs[0][4], DEFAULT.bone_width * px) and np.isclose(discs[0][3], 2 * DEFAULT.joint_radius * px)
    assert segs[-1][5:8] == [1.0, 1.0, 1.0]                                   # idle ring white
    assert "id 1" in rows["labels"][0][2] and "NONE" in rows["labels"][0][2]


def test_overlay_rows_pinch_and_pose_colours():
    from airstrings.td_adapter import BONES, RING_SEGMENTS, overlay_rows
    segs = overlay_rows(_states(None, pinch=True), DEFAULT)["segments"]
    assert np.allclose(segs[-1][5:8], [1.0, 0x9A / 255, 0x3C / 255])          # RING_PINCH
    segs = overlay_rows(_states("open"), DEFAULT)["segments"]
    assert len(segs) == len(BONES) + 3 * RING_SEGMENTS                         # palm ring while OPEN is held
    assert np.allclose(segs[-1][5:8], [0x4F / 255, 0xF6 / 255, 1.0])          # OPEN → GROWL colour
