"""Record raw hands to JSONL and replay them (P2-R08). One line per frame:
{"t": float, "hands": [{"label": str, "score": float, "lm": [[x, y, z], … 21]}]}. v1 files with [x, y] read as z = 0."""

import json
from collections.abc import Iterator

import numpy as np

from airstrings.hands import RawHand

DECIMALS = 6  # 1e-6 W is far below tracker noise and keeps a 60 s session to a few MB


class HandRecorder:
    def __init__(self, path):
        self._f = open(path, "w", encoding="utf-8")

    def write(self, t: float, raw: list[RawHand]):
        hands = [{"label": h.label, "score": round(float(h.score), DECIMALS),
                  "lm": np.round(np.asarray(h.landmarks, dtype=float), DECIMALS).tolist()} for h in raw]
        self._f.write(json.dumps({"t": round(float(t), DECIMALS), "hands": hands}) + "\n")
        self._f.flush()  # a crash loses at most the line being written

    def close(self):
        self._f.close()


class HandReplay:
    def __init__(self, path):
        self.path = path

    def frames(self) -> Iterator[tuple[float, list[RawHand]]]:
        with open(self.path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        for n, line in enumerate(lines, 1):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                if n == len(lines):  # a session cut short mid-write
                    return
                raise ValueError(f"{self.path}: line {n} is not valid JSON") from None
            yield rec["t"], [RawHand(h["label"], h["score"], _to_xyz(h["lm"])) for h in rec["hands"]]


def _to_xyz(lm) -> np.ndarray:
    a = np.asarray(lm, dtype=float)
    return a if a.shape[1] == 3 else np.column_stack([a, np.zeros(len(a))])
