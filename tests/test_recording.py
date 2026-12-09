import json

import numpy as np

from airstrings.hands import RawHand
from airstrings.recording import HandRecorder, HandReplay
from tests.fixtures.handgen import pinch_hand, posed_hand, sequence
from tools import replay_report


def test_record_replay_roundtrip(tmp_path):
    rng, path, frames = np.random.default_rng(5), tmp_path / "s.jsonl", []
    for k in range(100):
        frames.append((k / 60 + 1000.0, [RawHand(lab, float(rng.random()), rng.random((21, 3)) - [0, 0, 0.5])
                                         for lab in ("Left", "Right")[: k % 3]]))
    rec = HandRecorder(path)
    for t, raw in frames:
        rec.write(t, raw)
    rec.close()
    back = list(HandReplay(path).frames())
    assert len(back) == 100
    for (t0, a), (t1, b) in zip(frames, back):
        assert abs(t0 - t1) <= 1e-6 and len(a) == len(b)
        for x, y in zip(a, b):
            assert x.label == y.label and abs(x.score - y.score) <= 1e-6
            assert y.landmarks.shape == (21, 3) and np.allclose(x.landmarks, y.landmarks, atol=1e-6)


def test_replay_accepts_2d_files(tmp_path):
    path = tmp_path / "v1.jsonl"
    path.write_text(json.dumps({"t": 0.5, "hands": [{"label": "Left", "score": 0.9, "lm": [[0.1, 0.2]] * 21}]}) + "\n")
    (t, [h]), = HandReplay(path).frames()
    assert t == 0.5 and h.landmarks.shape == (21, 3) and not h.landmarks[:, 2].any()


def test_replay_skips_truncated_last_line(tmp_path):
    path = tmp_path / "cut.jsonl"
    rec = HandRecorder(path)
    for k in range(10):
        rec.write(k / 60, [RawHand("Left", 0.9, posed_hand("open"))])
    rec.close()
    with open(path, "a") as f:
        f.write('{"t": 0.2, "ha')
    assert len(list(HandReplay(path).frames())) == 10


def test_replay_edges_identical_twice(tmp_path):
    poses = [posed_hand("relaxed")] * 10 + [pinch_hand((0.5, 0.3), 0.12, 0.1)] * 10 \
        + [posed_hand("relaxed")] * 10 + [posed_hand("fist")] * 15
    path = tmp_path / "s.jsonl"
    rec = HandRecorder(path)
    for t, raw in sequence([[lm] for lm in poses]):
        rec.write(t, raw)
    rec.close()
    first, second = replay_report.edges(path), replay_report.edges(path)
    assert first == second
    kinds = [(e[2], e[3]) for e in first]
    assert kinds.count(("pinch", "on")) == 1 and kinds.count(("pinch", "off")) == 1
    assert kinds.count(("pose", "enter")) == 1 and len(kinds) == 3
