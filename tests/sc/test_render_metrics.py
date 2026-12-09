"""PRD Phase 1 Task 1.1: tone metrics on NRT renders (test block copied verbatim from the PRD)."""
import numpy as np
import pytest

from tools.audio_metrics import (chug_gaps_db, level_db, limiter_gr_db, loudness_lufs, mute_drop_db, onset_ms,
                                 pitch_cents_error, retune_transient_db, segment_lufs, superposition_error_db,
                                 true_peak_dbtp)
from tests.sc.phrase_helpers import tune_ops

PRESETS = ["electric_B_per_string", "electric_A_one_amp", "electric_C_brostep"]
AMP_PER_STRING = ["electric_B_per_string", "electric_C_brostep"]
B = "electric_B_per_string"
PROBE = [(0.2, 39), (5.2, 48), (10.2, 60), (15.2, 72), (20.2, 84), (25.2, 92)]
FORCES = [0.1, 0.3, 0.6, 0.95]                                   # dynamics.json: plucks at 0.3 + 2i

@pytest.mark.parametrize("preset", PRESETS)
def test_pitch_within_5_cents(render, preset):                   # probe, dry (reference: +0.3 c)
    w = render(preset, "dry", "probe")
    for t0, midi in PROBE:
        assert abs(pitch_cents_error(w, t0 + 0.3, t0 + 1.3, midi)) <= 5

@pytest.mark.parametrize("preset", AMP_PER_STRING)
def test_mute_drops_40db_within_60ms(render, preset):            # mute, dry (reference: 70 / 98 / 89 dB)
    w = render(preset, "dry", "mute")
    for t in (1.3, 2.8, 4.3):                                     # E♭2, C4, A♭5
        assert mute_drop_db(w, t, after=0.06) >= 40

def test_chugs_stop_dead(render):                                 # mute, dry: gap before each next chug
    assert min(chug_gaps_db(render(B, "dry", "mute"), [5.0, 5.2, 5.4])) >= 40

@pytest.mark.parametrize("preset", PRESETS)
def test_retune_has_no_transient(render, preset):                 # retune, dry (reference: ≤ +0.6 dB)
    w = render(preset, "dry", "retune"); tunes = tune_ops("retune")    # [(t, midi), …] from the phrase
    assert max(v for v in retune_transient_db(w, [t for t, _ in tunes]) if v is not None) <= 3.0

@pytest.mark.parametrize("preset", PRESETS)
def test_retune_steps_land_on_scale(render, preset):              # retune, dry (reference: ≤ 2.3 c)
    w = render(preset, "dry", "retune")
    for t, midi in tune_ops("retune")[:9]:                        # the upward run; the note decays on the way back
        assert abs(pitch_cents_error(w, t + 0.06, t + 0.17, midi)) <= 10

@pytest.mark.parametrize("preset", PRESETS)
def test_loudness_matched(render, preset):                        # reference: −17.99 / −17.91 / −17.87
    assert abs(loudness_lufs(render(preset, "full", "audition")) + 18.0) <= 1.5

@pytest.mark.parametrize("preset", PRESETS)
def test_true_peak_below_minus_1(render, preset):                 # reference: −3.3 / −6.9 / −4.2 dBTP
    assert true_peak_dbtp(render(preset, "full", "audition")) <= -1.0

def test_limiter_idle_on_reference_phrase(render):                # gain staging leaves headroom (reference p95: 0.01 dB)
    gr = limiter_gr_db(render(B, "full", "audition"), render(B, "nolim", "audition"), delay=0.004)
    assert np.percentile(gr, 95) <= 0.5

def test_sustain(render):                                         # probe, full: high-gain sustain (reference ≤ 8.3 dB)
    w = render(B, "full", "probe")
    for t0, midi in PROBE[:4]:                                    # E♭2 … C5
        assert level_db(w, t0, t0 + 0.3) - level_db(w, t0 + 1.95, t0 + 2.05, "mean") <= 10

def test_note_loudness_spread(render):                            # reference: 6.2 LU across E♭2 … A♭6
    w = render(B, "full", "probe"); v = [segment_lufs(w, t0 + 0.05, t0 + 2.05) for t0, _ in PROBE]
    assert max(v) - min(v) <= 8

def test_onset_within_10ms(render):                               # scheduled pluck → −20 dB of its peak (reference 3.3–8.5 ms, includes the 4 ms limiter)
    w = render(B, "full", "probe")
    assert all(onset_ms(w, t0 + 0.001) <= 10 for t0, _ in PROBE)

@pytest.mark.parametrize("preset", AMP_PER_STRING)
def test_dynamics_force_matters(render, preset):                  # reference B: peaks −34.9 −26.4 −22.6 −22.0
    w = render(preset, "full", "dynamics")
    peaks = [level_db(w, 0.3 + 2 * i, 0.5 + 2 * i) for i in range(4)]
    later = [level_db(w, 1.25 + 2 * i, 1.35 + 2 * i, "mean") for i in range(4)]
    assert all(b > a for a, b in zip(peaks, peaks[1:]))
    peak_min = 8 if preset == "electric_C_brostep" else 9         # C's reference measures 8.2 dB (COBRA, 2026-12-09)
    assert peaks[-1] - peaks[0] >= peak_min and later[-1] - later[0] >= 15

@pytest.mark.parametrize("preset", AMP_PER_STRING)
def test_amp_per_string_keeps_chords_clean(render, preset):       # reference: −139 dB
    solos = [render(preset, "raw", f"strum_solo_{k}") for k in range(5)]
    assert superposition_error_db(render(preset, "raw", "strum"), solos) <= -60

def test_superposition_detects_shared_amp(render):                # proves the test can fail (reference A: +2.1 dB)
    solos = [render("electric_A_one_amp", "raw", f"strum_solo_{k}") for k in range(5)]
    assert superposition_error_db(render("electric_A_one_amp", "raw", "strum"), solos) >= -20


def test_onset_and_cliff_detectors_on_exact_timing(render):      # the live timing test's detectors (mute, full)
    import json
    from tools.audio_metrics import cliffs, onsets
    from tools.nrt import PHRASES
    events = json.loads((PHRASES / "mute.json").read_text())["events"]
    x = render(B, "full", "mute")
    for found, op, late in ((onsets(x), "pluck", 0.010), (cliffs(x), "mute", 0.025)):   # measured 3-9 / 15-20 ms
        want = [e["t"] for e in events if e["op"] == op]
        assert len(found) == len(want)
        assert all(0 <= f - w <= late for f, w in zip(found, want))
