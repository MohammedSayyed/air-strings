"""Live timing (DEC-23): every message reaches the engine in a bundle stamped with its time + OSC_LATENCY_MS, and the
server plays it at that stamp, so command-path delays shorter than the latency never reach the audio. The G1 timing
diagnosis found scsynth delaying plain commands by 35-255 ms on a loaded Mac, which smeared plucks and let late mutes
run into the next chug; this test fails on that.

Plays mute.json live and records it from the phrase's t = 0, to the sample. Plays through the default output: keep
the volume low."""
import json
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

    want = [e["t"] for e in events if e["op"] == "pluck"]
    got = onsets(x)
    assert len(got) == len(want), f"onsets {got} for plucks at {want}"
    err_ms = [round((g - w) * 1000, 1) for g, w in zip(got, want)]
    assert max(map(abs, err_ms)) <= 15, err_ms          # offline render: +3 ... +9 ms (limiter delay + attack)
    gaps = [round(g, 1) for g in chug_gaps_db(x, CHUGS)]
    assert min(gaps) >= 30, gaps                         # full output; offline render: 35-36 dB
