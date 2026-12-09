"""Synthetic 21-landmark hands (MediaPipe order) in 3D, and the posture metrics Phase 2 specifies.
Units: hand units (|wrist - middle MCP| = 1). Image axes: x right, y DOWN, z toward the camera is negative (MediaPipe).
Palm faces the camera; flexion bends a finger toward the camera (-z)."""
import numpy as np

# finger: (MCP xy, bone lengths proximal/middle/distal, splay deg from vertical)
FINGERS = {"index": ((-0.32, -0.95), (0.42, 0.25, 0.22), -8), "middle": ((-0.05, -1.0), (0.46, 0.28, 0.23), 0),
           "ring": ((0.20, -0.95), (0.43, 0.27, 0.22), 6), "pinky": ((0.42, -0.85), (0.33, 0.20, 0.19), 14)}
IDX = {"index": (5, 6, 7, 8), "middle": (9, 10, 11, 12), "ring": (13, 14, 15, 16), "pinky": (17, 18, 19, 20)}
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)]
STRAIGHT, RELAXED, PINCHY, CURLED = (5, 8, 5), (25, 35, 25), (35, 50, 35), (85, 100, 70)


SPREAD = {"open": 1.8}                                             # a deliberate open palm has its fingers spread


def finger_points(mcp, lengths, splay_deg, flex):
    """Bend in the plane spanned by the finger direction (in the palm plane) and -z (toward the camera)."""
    d = np.array([np.sin(np.radians(splay_deg)), -np.cos(np.radians(splay_deg)), 0.0])
    toward = np.array([0.0, 0.0, -1.0])
    p = np.array([mcp[0], mcp[1], 0.0]); pts = [p.copy()]; ang = 0.0
    for L, a in zip(lengths, flex):
        ang += np.radians(a)
        v = np.cos(ang) * d + np.sin(ang) * toward
        p = p + L * v; pts.append(p.copy())
    return pts                                                      # MCP, PIP, DIP, TIP


def hand(pose="open"):
    lm = np.zeros((21, 3))
    flex = {"open": dict.fromkeys(FINGERS, STRAIGHT),
            "fist": dict.fromkeys(FINGERS, CURLED),
            "horns": {"index": STRAIGHT, "middle": CURLED, "ring": CURLED, "pinky": STRAIGHT},
            "point": {"index": STRAIGHT, "middle": CURLED, "ring": CURLED, "pinky": CURLED},
            "relaxed": dict.fromkeys(FINGERS, RELAXED),
            "pinch": {"index": PINCHY, "middle": RELAXED, "ring": RELAXED, "pinky": RELAXED}}[pose]
    for name, (mcp, lens, splay) in FINGERS.items():
        for i, p in zip(IDX[name], finger_points(mcp, lens, splay * SPREAD.get(pose, 1.0), flex[name])): lm[i] = p
    if pose in ("open", "relaxed"):                                 # thumb out to the side
        lm[1:5] = [(-0.30, -0.18, -0.05), (-0.55, -0.38, -0.08), (-0.74, -0.56, -0.10), (-0.88, -0.74, -0.11)]
    elif pose == "pinch":                                           # thumb tip meets the index tip
        tip = lm[8]
        lm[1:5] = [(-0.30, -0.18, -0.05), (-0.50, -0.40, -0.12), tip * 0.55 + np.array([-0.62, -0.62, -0.20]) * 0.45, tip + np.array([-0.03, 0.03, 0.0])]
    else:                                                           # thumb folded across the curled fingers
        lm[1:5] = [(-0.28, -0.20, -0.06), (-0.36, -0.45, -0.20), (-0.22, -0.62, -0.32), (-0.02, -0.70, -0.36)]
    return lm


def transform(lm, yaw_deg=0.0, roll_deg=0.0, scale=0.12, center=(0.5, 0.3)):
    """Yaw about the vertical (y) axis, roll in the image plane, then scale to frame widths and place."""
    a, r = np.radians(yaw_deg), np.radians(roll_deg)
    Ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    Rz = np.array([[np.cos(r), -np.sin(r), 0], [np.sin(r), np.cos(r), 0], [0, 0, 1]])
    p = (lm @ Ry.T) @ Rz.T * scale
    return p + np.array([center[0], center[1], 0.0])


# ---- metrics (the Phase 2 contract) -------------------------------------------------------------------
NOMINAL_REACH = {"index": 1.86, "middle": 1.95, "ring": 1.87, "pinky": 1.64}   # |tip - wrist| / hand size, open hand


def hand_size(lm): return float(np.linalg.norm(lm[9, :2] - lm[0, :2]))


def extension(lm, finger, mode="3d"):
    """0 = fully curled ... 1 = straight. 3d: tip-MCP distance / MCP-PIP-DIP-TIP chain length (x, y, z).
    2d: (|tip - wrist| / hand size) / NOMINAL_REACH[finger], capped at 1 (used when the tracker gives no z)."""
    i0, i1, i2, i3 = IDX[finger]
    if mode == "3d":
        chain = np.linalg.norm(lm[i1] - lm[i0]) + np.linalg.norm(lm[i2] - lm[i1]) + np.linalg.norm(lm[i3] - lm[i2])
        return float(np.linalg.norm(lm[i3] - lm[i0]) / max(chain, 1e-9))
    return float(min(1.0, np.linalg.norm(lm[i3, :2] - lm[0, :2]) / max(hand_size(lm), 1e-9) / NOMINAL_REACH[finger]))


def thumb_out(lm): return float(np.linalg.norm(lm[4, :2] - lm[5, :2]) / max(hand_size(lm), 1e-9))


def palm_area(lm):
    a, b, c = lm[0, :2], lm[5, :2], lm[17, :2]
    return float(0.5 * abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / max(hand_size(lm), 1e-9) ** 2)


def spread_deg(lm):
    u, v = lm[8, :2] - lm[5, :2], lm[20, :2] - lm[17, :2]
    return float(np.degrees(np.arccos(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12), -1, 1))))


def pinch_ratio(lm): return float(np.linalg.norm(lm[4, :2] - lm[8, :2]) / max(hand_size(lm), 1e-9))


T = dict(OPEN_EXT_MIN=0.92, EXT_MIN=0.85, CURL_MAX=0.60, THUMB_OUT_MIN=0.40, PALM_AREA_MIN=0.15, SPREAD_MIN_DEG=25,
         OPEN_STAY_PALM_AREA=0.10, FIST_STAY_EXT_MAX=0.75, HORNS_STAY_EXT_MIN=0.70, HORNS_STAY_CURL_MAX=0.75, PINCH_INDEX_EXT_MIN=0.45)


def raw_enter(lm, mode="3d"):
    e = {f: extension(lm, f, mode) for f in IDX}
    if all(v >= T["OPEN_EXT_MIN"] for v in e.values()) and thumb_out(lm) >= T["THUMB_OUT_MIN"] and palm_area(lm) >= T["PALM_AREA_MIN"] and spread_deg(lm) >= T["SPREAD_MIN_DEG"]:
        return "OPEN", e
    if all(v <= T["CURL_MAX"] for v in e.values()): return "FIST", e
    if e["index"] >= T["EXT_MIN"] and e["pinky"] >= T["EXT_MIN"] and e["middle"] <= T["CURL_MAX"] and e["ring"] <= T["CURL_MAX"]: return "HORNS", e
    return "NONE", e


def raw_stay(posture, lm, mode="3d"):
    e = {f: extension(lm, f, mode) for f in IDX}
    if posture == "OPEN": return all(v > T["CURL_MAX"] for v in e.values()) and palm_area(lm) >= T["OPEN_STAY_PALM_AREA"]
    if posture == "FIST": return sum(v >= T["FIST_STAY_EXT_MAX"] for v in e.values()) <= 1
    if posture == "HORNS": return min(e["index"], e["pinky"]) >= T["HORNS_STAY_EXT_MIN"] and max(e["middle"], e["ring"]) <= T["HORNS_STAY_CURL_MAX"]
    return False


def pinch_allowed(lm, mode="3d"): return extension(lm, "index", mode) >= T["PINCH_INDEX_EXT_MIN"]


def pose_at(pose, yaw=0.0, pitch=0.0, roll=0.0, scale=0.12, center=(0.5, 0.3)):
    a = np.radians(pitch); Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return transform(hand(pose) @ Rx.T, yaw_deg=yaw, roll_deg=roll, scale=scale, center=center)


if __name__ == "__main__":
    views = [(0, 0), (35, 0), (-35, 0), (0, 30), (0, -25), (-35, 20)]
    for pose in ["open", "relaxed", "pinch", "point", "horns", "fist"]:
        for mode in ("3d", "2d"):
            got = [raw_enter(pose_at(pose, y, p), mode)[0] for y, p in views]
            print(f"{pose:7s} {mode}: enters {got} | pinch allowed {[pinch_allowed(pose_at(pose, y, p), mode) for y, p in views]}")
    print("spread open/relaxed:", round(spread_deg(pose_at("open")), 1), round(spread_deg(pose_at("relaxed")), 1))
    for pose, post in [("relaxed", "OPEN"), ("open", "OPEN"), ("fist", "FIST"), ("horns", "HORNS")]:
        print(f"stay {post} with {pose}:", [raw_stay(post, pose_at(pose, y, p), m) for y, p in views for m in ("3d", "2d")])
