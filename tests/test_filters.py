import numpy as np

from airstrings.config import DEFAULT
from airstrings.filters import OneEuro, PointFilter2D


def test_one_euro_reduces_jitter_60pct():
    rng = np.random.default_rng(1); f = OneEuro(1.5, 6.0, 1.0)
    xs = 0.5 + rng.normal(0, 0.003, 600); ts = np.arange(600) / 60
    ys = [f(t, x) for t, x in zip(ts, xs)]
    assert np.std(ys[60:]) <= 0.4 * np.std(xs[60:])


def test_one_euro_ramp_lag_under_0_02():
    f = OneEuro(1.5, 6.0, 1.0); ts = np.arange(120) / 60; xs = 0.1 + 1.0 * ts
    ys = [f(t, x) for t, x in zip(ts, xs)]
    assert abs(xs[-1] - ys[-1]) <= 0.02


def test_one_euro_handles_irregular_dt():
    f = OneEuro(1.5, 6.0, 1.0)
    for t in [0, 0.016, 0.016, 0.15, 0.151, 0.4]:     # repeated and large gaps
        assert np.isfinite(f(t, 0.5))


def test_point_filter_matches_scalar_filters():       # elementwise on a (21, 3) array
    rng = np.random.default_rng(2); pf = PointFilter2D(DEFAULT)
    fs = [OneEuro(DEFAULT.one_euro_min_cutoff, DEFAULT.one_euro_beta, DEFAULT.one_euro_d_cutoff) for _ in range(63)]
    for k in range(30):
        p = rng.random((21, 3)); out = pf(k / 60, p)
        assert np.allclose(out.ravel(), [f(k / 60, v) for f, v in zip(fs, p.ravel())])
