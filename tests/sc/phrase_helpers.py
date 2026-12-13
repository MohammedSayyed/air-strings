"""Read test phrases (tests/fixtures/phrases) for expected values."""
import json
import pathlib

import numpy as np

PHRASES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "phrases"
OP_DELAY = 0.001  # the renderer schedules every op at t + 1 ms


def phrase(name):
    return json.loads((PHRASES / f"{name}.json").read_text())


def tune_ops(name):
    """The phrase's tune ops as [(t, midi), ...]."""
    return [(e["t"], e["midi"]) for e in phrase(name)["events"] if e["op"] == "tune"]


def lagged_bend(name, t, lag):
    """Bend (st) at times t: the phrase's bend ops held between ops (0 before the first), through a one-pole
    lag whose 60 dB time is `lag` (SC's Lag.kr), as the voice hears it."""
    bends = [(e["t"] + OP_DELAY, e["st"]) for e in phrase(name)["events"] if e["op"] == "bend"]
    bt = np.array([0.0] + [b[0] for b in bends])
    bv = np.array([0.0] + [b[1] for b in bends])
    rate = 750.0  # Hz, fine enough for a 40 ms lag
    grid = np.arange(min(0.0, float(np.min(t))), float(np.max(t)) + 1 / rate, 1 / rate)
    raw = bv[np.searchsorted(bt, grid, side="right") - 1]
    a = 1 - np.exp(-(1 / rate) / (lag / 6.91))
    out = np.zeros_like(raw)
    for i in range(1, len(raw)):
        out[i] = out[i - 1] + a * (raw[i] - out[i - 1])
    return np.interp(t, grid, out)
