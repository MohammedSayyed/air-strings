"""One Euro filter (Casiez, Roussel, Vogel 2012). Works elementwise on a float or a numpy array."""

import math

import numpy as np

DT_FLOOR = 0.001  # s; repeated or backwards timestamps never divide by zero (PRD review focus 4)


class OneEuro:
    def __init__(self, min_cutoff: float, beta: float, d_cutoff: float):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self):
        self.t = self.x = None
        self.dx = 0.0

    @staticmethod
    def _alpha(cutoff, dt):
        return 1.0 / (1.0 + 1.0 / (2 * math.pi * cutoff * dt))

    def __call__(self, t, x):
        if self.x is None:
            self.t, self.x, self.dx = t, x + 0.0, x * 0.0  # + 0.0 copies an array the caller may reuse
            return self.x
        dt = max(t - self.t, DT_FLOOR)
        a_d = self._alpha(self.d_cutoff, dt)
        self.dx = self.dx + a_d * ((x - self.x) / dt - self.dx)
        a = self._alpha(self.min_cutoff + self.beta * np.abs(self.dx), dt)
        self.x = self.x + a * (x - self.x)
        self.t = t
        return self.x


class PointFilter2D(OneEuro):
    """A One Euro over a whole point array (any shape: x, y and z alike), tuned from Config."""

    def __init__(self, config):
        super().__init__(config.one_euro_min_cutoff, config.one_euro_beta, config.one_euro_d_cutoff)
