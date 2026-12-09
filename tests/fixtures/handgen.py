"""Synthetic 21-landmark hands (MediaPipe order) in frame widths, ported from
reference/spike_analysis/handmodel.py (the model behind REF-D10). Image axes: x right, y down,
z negative toward the camera. Hand units: |wrist - middle MCP| = 1 before scaling."""

import numpy as np

from airstrings.hands import RawHand

# finger: (MCP xy, bone lengths proximal/middle/distal, splay deg from vertical)
_FINGERS = {"index": ((-0.32, -0.95), (0.42, 0.25, 0.22), -8), "middle": ((-0.05, -1.0), (0.46, 0.28, 0.23), 0),
            "ring": ((0.20, -0.95), (0.43, 0.27, 0.22), 6), "pinky": ((0.42, -0.85), (0.33, 0.20, 0.19), 14)}
_IDX = {"index": (5, 6, 7, 8), "middle": (9, 10, 11, 12), "ring": (13, 14, 15, 16), "pinky": (17, 18, 19, 20)}
_STRAIGHT, _RELAXED, _PINCHY, _CURLED = (5, 8, 5), (25, 35, 25), (35, 50, 35), (85, 100, 70)
_SPREAD = {"open": 1.8}  # a deliberate open palm has its fingers spread
_FLEX = {"open": dict.fromkeys(_FINGERS, _STRAIGHT),
         "fist": dict.fromkeys(_FINGERS, _CURLED),
         "horns": {"index": _STRAIGHT, "middle": _CURLED, "ring": _CURLED, "pinky": _STRAIGHT},
         "point": {"index": _STRAIGHT, "middle": _CURLED, "ring": _CURLED, "pinky": _CURLED},
         "relaxed": dict.fromkeys(_FINGERS, _RELAXED),
         "pinch": {"index": _PINCHY, "middle": _RELAXED, "ring": _RELAXED, "pinky": _RELAXED}}
POSES = tuple(_FLEX)


def _finger_points(mcp, lengths, splay_deg, flex):
    """Bend in the plane of the finger direction (in the palm plane) and -z (toward the camera)."""
    d = np.array([np.sin(np.radians(splay_deg)), -np.cos(np.radians(splay_deg)), 0.0])
    toward = np.array([0.0, 0.0, -1.0])
    p = np.array([mcp[0], mcp[1], 0.0]); pts = [p.copy()]; ang = 0.0
    for length, a in zip(lengths, flex):
        ang += np.radians(a)
        p = p + length * (np.cos(ang) * d + np.sin(ang) * toward); pts.append(p.copy())
    return pts  # MCP, PIP, DIP, TIP


def _hand(pose):
    lm = np.zeros((21, 3))
    for name, (mcp, lens, splay) in _FINGERS.items():
        for i, p in zip(_IDX[name], _finger_points(mcp, lens, splay * _SPREAD.get(pose, 1.0), _FLEX[pose][name])):
            lm[i] = p
    if pose in ("open", "relaxed"):  # thumb out to the side
        lm[1:5] = [(-0.30, -0.18, -0.05), (-0.55, -0.38, -0.08), (-0.74, -0.56, -0.10), (-0.88, -0.74, -0.11)]
    elif pose == "pinch":  # thumb tip meets the index tip
        tip = lm[8]
        lm[1:5] = [(-0.30, -0.18, -0.05), (-0.50, -0.40, -0.12),
                   tip * 0.55 + np.array([-0.62, -0.62, -0.20]) * 0.45, tip + np.array([-0.03, 0.03, 0.0])]
    else:  # thumb folded across the curled fingers
        lm[1:5] = [(-0.28, -0.20, -0.06), (-0.36, -0.45, -0.20), (-0.22, -0.62, -0.32), (-0.02, -0.70, -0.36)]
    return lm


def posed_hand(pose, center=(0.5, 0.3), scale=0.12, yaw=0.0, pitch=0.0, roll=0.0, z=True):
    """Pitch about x, yaw about y, roll in the image plane, then scale to frame widths and place the wrist."""
    p, a, r = np.radians(pitch), np.radians(yaw), np.radians(roll)
    rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    rz = np.array([[np.cos(r), -np.sin(r), 0], [np.sin(r), np.cos(r), 0], [0, 0, 1]])
    lm = _hand(pose) @ rx.T @ ry.T @ rz.T * scale + np.array([center[0], center[1], 0.0])
    if not z:
        lm[:, 2] = 0.0
    return lm


def open_hand(center, scale, angle=0.0):
    return posed_hand("open", center, scale, roll=angle)


def pinch_hand(center, scale, ratio, z=True):
    """The pinch pose with the thumb tip moved along lm8 → open thumb tip so the pinch ratio is exactly `ratio`."""
    lm = posed_hand("pinch", center, scale, z=z)
    d = posed_hand("open", center, scale, z=z)[4] - lm[8]
    size = np.linalg.norm(lm[9, :2] - lm[0, :2])
    lm[4] = lm[8] + d * (ratio * size / np.linalg.norm(d[:2]))
    return lm


def jitter(lm, sigma, rng):
    """Gaussian noise on every coordinate; a hand without z stays without z."""
    out = lm + rng.normal(0.0, sigma, lm.shape)
    if not lm[:, 2].any():
        out[:, 2] = 0.0
    return out


def sequence(frames, fps=60, t0=0.0, labels=("Left", "Right")):
    """frames: list (per frame) of lists of landmark arrays → [(t, [RawHand, ...]), ...]."""
    return [(t0 + k / fps, [RawHand(labels[i % len(labels)], 0.9, lm) for i, lm in enumerate(hands)])
            for k, hands in enumerate(frames)]
