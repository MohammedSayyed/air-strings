"""PRD Phase 1 Task 1.2: expression metrics on NRT renders (test block copied verbatim from the PRD)."""
import numpy as np
from scipy.stats import spearmanr

from tools.audio_metrics import (beat_wraps, difference_db, growl_response_centroid, lfo_minima, max_block_step,
                                 max_w_at_beats, pitch_cents_error, pitch_track, segment_lufs, wobble_rates)
from tests.sc.phrase_helpers import lagged_bend

B = "electric_B_per_string"


def test_whammy_tracks_bend(render):                              # whammy, dry (reference: holds +1 c, ramps ≤ 26 c)
    w = render(B, "dry", "whammy")
    for a, b, midi in [(0.5, 0.95, 72), (1.7, 1.95, 60), (2.36, 2.44, 72)]:
        assert abs(pitch_cents_error(w, a, b, midi)) <= 10
    t, m = pitch_track(w, 0.4, 2.45, 200, 700, frame=2048, hop=128)
    expected = 72 + lagged_bend("whammy", t, lag=0.04)               # the phrase's bend ops through a 60 dB-time 40 ms lag
    assert np.nanmax(np.abs(100 * (m - expected))) <= 60

def test_new_pluck_starts_bent(render):                           # G4 plucked at −5 st sounds D4, then G4 when released
    w = render(B, "dry", "whammy")
    assert abs(pitch_cents_error(w, 2.85, 3.5, 62)) <= 10
    assert abs(pitch_cents_error(w, 3.75, 4.15, 67)) <= 10

def test_growl_vowel_sweeps_up(render):                           # growl vs growl_off (same seed), reference ρ 0.99, ×1.84
    on, off = render(B, "dry", "growl"), render(B, "dry", "growl_off")
    c = [growl_response_centroid(on, off, 0.86 + 0.3 * i, 1.1 + 0.3 * i) for i in range(11)]   # w = 0, 0.1, … 1
    assert spearmanr(range(11), c)[0] >= 0.9 and c[-1] / c[0] >= 1.5

def test_growl_keeps_level(render):                               # reference: mean −0.1 LU, steps −3.1 … +2.6 LU
    on, off = render(B, "dry", "growl"), render(B, "dry", "growl_off")
    assert abs(segment_lufs(on, 0.9, 3.9) - segment_lufs(off, 0.9, 3.9)) <= 2
    assert all(abs(segment_lufs(on, 0.86 + 0.3 * i, 1.1 + 0.3 * i) - segment_lufs(off, 0.86 + 0.3 * i, 1.1 + 0.3 * i)) <= 4 for i in range(11))

def test_growl_depth_zero_is_bypass(render):                      # after depth → 0 at 4.2 s the two renders match exactly
    on, off = render(B, "dry", "growl"), render(B, "dry", "growl_off")
    assert difference_db(on, off, 4.45, 4.75) <= -90

def test_wobble_rates(render):                                    # debug channels; reference exact
    r = wobble_rates(render(B, "debug", "wobble"))
    for seg, hz in {"1/4@150": 2.5, "1/8@150": 5.0, "1/8T@150": 7.5, "1/16@150": 10.0, "1/16@120": 8.0}.items():
        assert abs(r[seg] / hz - 1) <= 0.01

def test_wobble_changes_land_on_the_beat(render):                 # requests at 2.131, 3.711, 5.371 s land at 2.4, 4.0, 5.6 s
    w = render(B, "debug", "wobble"); wraps = beat_wraps(w)
    for req, new_period in [(2.131, 0.2), (3.711, 0.4 / 3), (5.371, 0.1)]:
        first_new = lfo_minima(w, after=req, spacing=new_period)[0]
        assert min(abs(first_new - x) for x in wraps) <= 0.002

def test_wobble_is_continuous_and_beat_locked(render):            # reference: max step 0.04, |w| at beats ≤ 0.002
    w = render(B, "debug", "wobble")
    assert max_block_step(w, 0.56, 7.98) <= 0.08 and max_w_at_beats(w, 0.6, 7.95) <= 0.02
