"""Hand pose metrics and the pose detector (Phase 2, brief §6, Appendix C.7, REF-D10).

Formulas ported from reference/spike_analysis/handmodel.py. Extension: 0 = fully curled … 1 = straight."""

import numpy as np

from airstrings.config import DEFAULT

FINGERS = ("index", "middle", "ring", "pinky")
IDX = {"index": (5, 6, 7, 8), "middle": (9, 10, 11, 12), "ring": (13, 14, 15, 16), "pinky": (17, 18, 19, 20)}
EPS = 1e-9


def hand_size(lm) -> float:
    """|wrist − middle MCP| in x, y."""
    return float(np.linalg.norm(lm[9, :2] - lm[0, :2]))


def metric_mode(lm, config) -> str:
    if config.posture_metric in ("3d", "2d"):
        return config.posture_metric
    return "3d" if np.any(lm[:, 2] != 0) else "2d"


def finger_extension(lm, finger, mode, config=DEFAULT) -> float:
    """3d: |tip − MCP| ÷ chain length MCP-PIP-DIP-TIP (x, y, z).
    2d: (|tip − wrist| ÷ hand size) ÷ NOMINAL_REACH[finger], capped at 1."""
    i0, i1, i2, i3 = IDX[finger]
    if mode == "3d":
        chain = sum(np.linalg.norm(lm[b] - lm[a]) for a, b in ((i0, i1), (i1, i2), (i2, i3)))
        return float(np.linalg.norm(lm[i3] - lm[i0]) / max(chain, EPS))
    reach = np.linalg.norm(lm[i3, :2] - lm[0, :2]) / max(hand_size(lm), EPS)
    return float(min(1.0, reach / dict(config.nominal_reach)[finger]))
