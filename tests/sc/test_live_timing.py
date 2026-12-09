"""Live timing (DEC-23): every message reaches the engine in a bundle stamped with its time + OSC_LATENCY_MS, and the
server plays it at that stamp, so command-path delays shorter than the latency never reach the audio. The G1 timing
diagnosis found scsynth delaying plain commands by 11 ms typically and up to 0.6 s on a loaded Mac, which smeared plucks and let late mutes
run into the next chug; this test fails on that.

Plays mute.json live and records it from the phrase's t = 0, to the sample. Plays through the default output: keep
the volume low."""
import json
import os
import time

from tools.audio_metrics import chug_gaps_db, onsets
from tools.nrt import PHRASES
from tools.osc_phrase import play

LEAD = 1.0                         # s from now to the phrase's t = 0: the engine prepares the recording file first
CHUGS = [5.0, 5.2, 5.4, 5.6]       # mute.json: E♭2 plucked every 0.2 s, muted 0.11 s after each pluck


def test_mute_phrase_plays_on_time_live(fresh, tmp_path):
    events = json.loads((PHRASES / "mute.json").read_text())["events"]
    at = time.time() + LEAD
    fresh.record(tmp_path / "mute.wav", at=at)
    play(PHRASES / "mute.json", start=at)
    fresh.sync()
    x = fresh.stop()
    lates = [ln.strip() for ln in list(fresh.proc.lines) if ln.startswith("late ")]
    # a G1 check on a quiet machine only (COBRA, 2026-12-09): a busy Mac stalls scsynth past the 30 ms stamp
    why = f"load average {os.getloadavg()[0]:.1f}; scsynth: {lates[-6:] or 'no late bundles'}"

    want = [e["t"] for e in events if e["op"] == "pluck"]
    got = onsets(x)
    assert len(got) == len(want), f"onsets {got} for plucks at {want}; {why}"
    err_ms = [round((g - w) * 1000, 1) for g, w in zip(got, want)]
    assert max(map(abs, err_ms)) <= 15, (err_ms, why)         # offline render: +3 ... +9 ms (limiter delay + attack)
    gaps = [round(g, 1) for g in chug_gaps_db(x, CHUGS)]
    assert min(gaps) >= 30, (gaps, why)                     # full output; offline render: 35-36 dB
