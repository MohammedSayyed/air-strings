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
