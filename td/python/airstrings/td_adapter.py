"""The only TD-facing module (brief §7). Thin: it parses the plugin's text and fills Table DATs; the logic is in the core.

Plugin mapping (MediaPipe TD plugin v0.6.1, read from /project1/input/camera_gate, a copy of MediaPipe's `hands` DAT,
or `no_hands` while the camera is off). The text is a MediaPipe Tasks GestureRecognizerResult in JSON:

| JSON                                          | RawHand                                      |
|-----------------------------------------------|----------------------------------------------|
| gestureResults.landmarks[h][i].x              | landmarks[i, 0] as is (0…1 of the width)     |
| gestureResults.landmarks[h][i].y (down)       | landmarks[i, 1] × FRAME_ASPECT               |
| gestureResults.landmarks[h][i].z              | landmarks[i, 2] as is (width-normalised, wrist origin, − toward the camera) |
| gestureResults.handedness[h][0].categoryName  | label                                        |
| gestureResults.handedness[h][0].score         | score                                        |

z is present (MediaPipe always fills it), so poses use the 3D metric. worldLandmarks (metres) exist but are unused.
The plugin's helper channels and gesture classifier are not used: pinch and poses are our own measurements.
"""

import json

import numpy as np

from airstrings.config import DEFAULT
from airstrings.hands import RawHand
from airstrings.postures import FINGERS, finger_extension, metric_mode

HANDS_COLUMNS = ["id", "stale", "pinch_active", "pinch_ratio", "pinch_x", "pinch_y", "index_x", "index_y",
                 "thumb_x", "thumb_y", "posture", *(f"ext_{f}" for f in FINGERS), "palm_x", "palm_y", "speed"]


def parse_hands(text: str, config) -> list[RawHand]:
    if not text.strip():
        return []
    res = json.loads(text).get("gestureResults", {})
    hands, scale = [], np.array([1.0, config.frame_aspect, 1.0])
    for k, lm in enumerate(res.get("landmarks", [])):
        cats = res.get("handedness", [])
        cat = cats[k][0] if k < len(cats) and cats[k] else {}
        xyz = np.array([[p["x"], p["y"], p.get("z", 0.0)] for p in lm], dtype=float) * scale
        hands.append(RawHand(cat.get("categoryName", ""), float(cat.get("score", 0.0)), xyz))
    return hands


def read_hands(source_op) -> list[RawHand]:
    """Live hands from a DAT holding the plugin's result (input/camera_gate)."""
    return parse_hands(source_op.text, DEFAULT)


def hands_to_tables(states, hands_dat, joints_dat):
    """One row per hand in `hands` (HANDS_COLUMNS) and 21 rows per hand in `joints` (id, i, x, y)."""
    hands_dat.clear()
    hands_dat.appendRow(HANDS_COLUMNS)
    joints_dat.clear()
    joints_dat.appendRow(["id", "i", "x", "y"])
    for s in states:
        lm = s.landmarks
        ext = [finger_extension(lm, f, metric_mode(lm, DEFAULT)) for f in FINGERS]
        hands_dat.appendRow([s.id, int(s.stale), int(s.pinch.active), s.pinch.ratio, *s.pinch.point, *s.index_tip,
                             *s.thumb_tip, s.posture.posture.value, *ext, *s.palm, s.speed])
        for i, (x, y) in enumerate(lm[:, :2]):
            joints_dat.appendRow([s.id, i, x, y])
