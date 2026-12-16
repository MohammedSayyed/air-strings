import time

import numpy as np

from airstrings.config import DEFAULT
from airstrings.hands import HandInput, RawHand
from tests.fixtures.handgen import jitter, posed_hand


def test_hand_pipeline_under_1ms():                     # P2-R10: 2 hands, pinch and poses on
    rng, hi = np.random.default_rng(6), HandInput(DEFAULT)
    a, b = posed_hand("open", (0.3, 0.3)), posed_hand("pinch", (0.7, 0.3))
    frames = [[RawHand("Left", 0.9, jitter(a, 0.002, rng)), RawHand("Right", 0.9, jitter(b, 0.002, rng))]
              for _ in range(1000)]
    t0 = time.perf_counter()
    for k, raw in enumerate(frames):
        assert len(hi.update(raw, k / 60)) == 2
    mean_ms = (time.perf_counter() - t0) / 1000 * 1000
    assert mean_ms < 1.0, f"{mean_ms:.3f} ms per frame"
