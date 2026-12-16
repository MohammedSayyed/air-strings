"""The only TD-facing module (brief §7). Thin: it parses the plugin's text and fills Table DATs and the overlay's
Script CHOPs; the logic is in the core.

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
import math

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


def hands_to_tables(states, hands_dat):
    """One row per hand in `hands` (HANDS_COLUMNS)."""
    hands_dat.clear()
    hands_dat.appendRow(HANDS_COLUMNS)
    for s in states:
        lm = s.landmarks
        ext = [finger_extension(lm, f, metric_mode(lm, DEFAULT)) for f in FINGERS]
        hands_dat.appendRow([s.id, int(s.stale), int(s.pinch.active), s.pinch.ratio, *s.pinch.point, *s.index_tip,
                             *s.thumb_tip, s.posture.posture.value, *ext, *s.palm, s.speed])


# ---- overlay (P2-R09): instance rows for two Geometry COMPs, a unit rectangle and a unit disc ----
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
         (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)]  # MediaPipe order
PX_REF_WIDTH = 1280  # Appendix C.6: px values are at 1280 wide and scale with the frame width
RING_SEGMENTS = 32  # a ring is drawn as this many short segments: smoothness, not a tunable
SEG_COLUMNS = ["tx", "ty", "rz", "sx", "sy", "cr", "cg", "cb", "tz"]
DISC_COLUMNS = ["tx", "ty", "sx", "sy", "cr", "cg", "cb", "tz"]
LAYER = {"bone": 0.0, "joint": 0.001, "ring": 0.002, "palm": 0.003}  # draw order toward the camera
POSE_ROLE = {"OPEN": "GROWL", "FIST": "WHAMMY", "HORNS": "WOBBLE"}  # brief §6; Phase 3 owns roles


def _rgb(hex_color):
    return [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def _segment(a, b, width, rgb, layer):
    (x0, y0), (x1, y1) = a, b
    return [(x0 + x1) / 2, (y0 + y1) / 2, math.degrees(math.atan2(y1 - y0, x1 - x0)),
            math.hypot(x1 - x0, y1 - y0), width, *rgb, LAYER[layer]]


def _ring(center, radius, stroke, rgb, layer):
    pts = [(center[0] + radius * math.cos(2 * math.pi * k / RING_SEGMENTS),
            center[1] + radius * math.sin(2 * math.pi * k / RING_SEGMENTS)) for k in range(RING_SEGMENTS + 1)]
    segs = [_segment(pts[k], pts[k + 1], stroke, rgb, layer) for k in range(RING_SEGMENTS)]
    for s in segs:
        s[3] += stroke  # overlap the joints so the ring has no gaps
    return segs


def overlay_rows(states, config) -> dict:
    """Segments (bones, tip rings, palm ring), discs (joints) and labels (x, y, text) in drawn space: x right, y up."""
    px, aspect = 1 / PX_REF_WIDTH, config.frame_aspect
    segs, discs, labels = [], [], []
    for s in states:
        p = [(float(x), aspect - float(y)) for x, y in s.landmarks[:, :2]]
        segs += [_segment(p[a], p[b], config.bone_width * px, _rgb(config.bone_color), "bone") for a, b in BONES]
        d = 2 * config.joint_radius * px
        discs += [[x, y, d, d, *_rgb(config.joint_color), LAYER["joint"]] for x, y in p]
        ring = _rgb(config.ring_pinch if s.pinch.active else config.ring_idle)
        for tip in (4, 8):
            segs += _ring(p[tip], config.ring_radius * px, config.ring_stroke * px, ring, "ring")
        pose = s.posture.posture.value
        if pose in POSE_ROLE:
            segs += _ring((s.palm[0], aspect - s.palm[1]), config.role_ring_radius, config.role_ring_width * px,
                          _rgb(dict(config.role_colors)[POSE_ROLE[pose]]), "palm")
        mode = metric_mode(s.landmarks, config)
        ext = " ".join(f"{f[0]} {finger_extension(s.landmarks, f, mode, config):.2f}" for f in FINGERS)
        labels.append((p[0][0], p[0][1], f"id {s.id} {pose}{' (stale)' if s.stale else ''}\n{ext}"))
    return {"segments": segs, "discs": discs, "labels": labels}


def overlay_columns(rows, cols) -> np.ndarray:
    """Instance rows -> (len(cols), n) float32 with one contiguous row per channel (Script CHOP copyNumpyArray)."""
    return np.ascontiguousarray(np.asarray(rows, dtype=np.float32).reshape(-1, len(cols)).T)


def overlay_to_chops(states, config, segments_chop, discs_chop) -> list:
    """Hands the instance columns to the two Script CHOPs and cooks them; returns the labels for the label TOPs.
    CHOPs, not table DATs: formatting ~2000 cells a frame into a table cost 1.2 ms of the 1 ms budget (G2)."""
    rows = overlay_rows(states, config)
    for chop, cols, key in ((segments_chop, SEG_COLUMNS, "segments"), (discs_chop, DISC_COLUMNS, "discs")):
        chop.store("columns", (cols, overlay_columns(rows[key], cols)))
        chop.cook(force=True)
    return rows["labels"]


def cook_instances(script_op):
    """The overlay Script CHOPs' onCook: one channel per column, one sample per instance."""
    cols, data = script_op.fetch("columns", ((), np.zeros((0, 0), np.float32)), search=False)
    if data.shape[1] == 0:  # a CHOP keeps one sample even when asked for none: make it one instance at scale 0
        data = np.zeros((len(cols), 1), np.float32)
    script_op.clear()
    script_op.numSamples = data.shape[1]
    for name, values in zip(cols, data):
        script_op.appendChan(name).copyNumpyArray(values)
