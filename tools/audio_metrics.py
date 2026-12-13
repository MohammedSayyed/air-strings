"""Audio metrics for the Phase 1 sound tests, ported from reference/spike_analysis/electric_metrics.py.

Every function takes audio as a float array of shape (samples, channels) at 48 kHz; channels 0-1 are the
stereo mix (debug renders add w_eff and beat on channels 2-3). Times are in seconds.
"""
import librosa
import numpy as np
import pyloudnorm as pyln
from scipy.signal import butter, resample_poly, sosfilt

SR = 48000


def mono(x):
    return x[:, :2].mean(axis=1)


def env_db(x, hop_ms=2.0):
    hop = int(SR * hop_ms / 1000)
    rms = librosa.feature.rms(y=mono(x), frame_length=hop * 4, hop_length=hop, center=True)[0]
    return 20 * np.log10(rms + 1e-12), np.arange(len(rms)) * hop / SR


def loudness_lufs(x):
    return float(pyln.Meter(SR).integrated_loudness(x[:, :2]))


def true_peak_dbtp(x):
    return float(20 * np.log10(np.abs(resample_poly(x[:, :2], 4, 1, axis=0)).max()))


def segment_lufs(x, t0, t1):
    """Integrated loudness of [t0, t1]: 0.4 s blocks, or 0.2 s for segments shorter than 0.4 s (as the reference)."""
    block = 0.4 if t1 - t0 >= 0.4 else 0.2
    return float(pyln.Meter(SR, block_size=block).integrated_loudness(x[int(t0 * SR):int(t1 * SR), :2]))


def pitch_track(x, t0, t1, fmin, fmax, frame=4096, hop=256):
    """pYIN over [t0, t1] -> (times, midi); unvoiced frames are NaN."""
    a, b = int(t0 * SR), int(t1 * SR)
    f0, _, _ = librosa.pyin(mono(x)[a:b], fmin=fmin, fmax=fmax, sr=SR, frame_length=frame, hop_length=hop,
                            resolution=0.02, center=True)
    t = t0 + librosa.times_like(f0, sr=SR, hop_length=hop)
    return t, librosa.hz_to_midi(f0)


def pitch_cents_error(x, t0, t1, midi):
    f = librosa.midi_to_hz(midi)
    _, m = pitch_track(x, t0, t1, f / 1.6, f * 1.6)
    m = m[np.isfinite(m)]
    return float(100 * (np.median(m) - midi)) if len(m) else float("nan")


def level_db(x, t0, t1, mode="max"):
    d, t = env_db(x)
    s = (t >= t0) & (t <= t1)
    return float(d[s].max() if mode == "max" else d[s].mean())


def mute_drop_db(x, t_mute, after=0.06):
    return level_db(x, t_mute - 0.15, t_mute - 0.02) - level_db(x, t_mute + after, t_mute + after + 0.04)


def chug_gaps_db(x, times):
    """For each chug at t: its peak in [t, t+0.1] minus the quietest point in [t+0.17, t+0.199]."""
    d, t = env_db(x)
    return [float(d[(t >= tc) & (t <= tc + 0.1)].max() - d[(t >= tc + 0.17) & (t <= tc + 0.199)].min()) for tc in times]


def retune_transient_db(x, times, win=0.012):
    """HF (> 6 kHz) energy in [t-2 ms, t+12 ms] minus the louder of the 50 ms windows before and after: a click scores
    high, a note that simply got brighter or darker does not. Steps where the note is below -50 dBFS are None."""
    h = sosfilt(butter(4, 6000, "hp", fs=SR, output="sos"), mono(x))

    def r(a, b):
        return 20 * np.log10(np.sqrt(np.mean(h[int(a * SR):int(b * SR)] ** 2)) + 1e-12)

    out = []
    for t in times:
        if level_db(x, t - 0.06, t - 0.01, "mean") < -50:
            out.append(None)
            continue
        out.append(float(r(t - 0.002, t + win) - max(r(t - 0.06, t - 0.01), r(t + 0.02, t + 0.07))))
    return out


def onset_ms(x, t0):
    """Milliseconds from t0 until the level first reaches 20 dB below the peak of [t0-10 ms, t0+100 ms]."""
    d, tt = env_db(x, 0.25)
    s = (tt >= t0 - 0.01) & (tt <= t0 + 0.1)
    pk = d[s].max()
    return float(1000 * (tt[s][np.argmax(d[s] >= pk - 20)] - t0))


def _edges(d, t, span, step, sign, mark):
    """Times where the level moves `step` dB (sign +1 up, -1 down) within `span` frames, each at the frame where it
    first got `mark` dB past its starting level. Edges closer than 50 ms count once."""
    out = []
    for k in np.where(sign * (d[span:] - d[:-span]) > step)[0]:
        if out and t[k] - out[-1] < 0.05:
            continue
        out.append(float(t[k + int(np.argmax(sign * (d[k:k + span + 1] - d[k]) >= mark))]))
    return out


def onsets(x):
    """Every pluck onset in a recording: the level rises 15 dB within 5 ms (4 ms frames), timed where it is 10 dB up.
    For phrases whose plucks start from silence or a muted string (mute.json); a held note's ripple never counts."""
    d, t = env_db(x, 1.0)
    return _edges(d, t, 5, 15, +1, 10)


def cliffs(x):
    """Every mute in a recording: the level falls 12 dB within 30 ms (20 ms frames, so a low note's pitch ripple never
    counts), timed where it is 6 dB down."""
    d, t = env_db(x, 5.0)
    return _edges(d, t, 6, 12, -1, 6)


def superposition_error_db(mix, solos, t0=0.45, t1=3.0):
    a, b = int(t0 * SR), int(t1 * SR)
    m = mix[a:b, :2]
    s = sum(x[a:b, :2] for x in solos)
    return float(10 * np.log10(np.sum((m - s) ** 2) / np.sum(m ** 2) + 1e-30))


def difference_db(a, b, t0, t1):
    """Energy of a - b over [t0, t1] relative to b, in dB (-300 when identical)."""
    i, j = int(t0 * SR), int(t1 * SR)
    sa, sb = a[i:j, :2], b[i:j, :2]
    return float(10 * np.log10(np.sum((sa - sb) ** 2) / np.sum(sb ** 2) + 1e-30))


def limiter_gr_db(full, nolim, delay):
    """Gain reduction of the limiter per 50 ms block (dB), for blocks where the unlimited signal is above -50 dBFS.
    `delay` is the limiter's latency (2 x lookahead), removed from `full` before comparing."""
    full = full[int(delay * SR):]
    nolim = nolim[:len(full)]
    hop = int(0.05 * SR)
    n = len(full) // hop
    rf = np.sqrt((mono(full)[:n * hop].reshape(n, hop) ** 2).mean(1))
    rn = np.sqrt((mono(nolim)[:n * hop].reshape(n, hop) ** 2).mean(1))
    act = rn > 10 ** (-50 / 20)
    return 20 * np.log10((rn[act] + 1e-12) / (rf[act] + 1e-12))


# ---- growl -----------------------------------------------------------------------------------------------------

def growl_response_centroid(on, off, t0, t1, lo=150, hi=4000):
    """Spectral centroid of the growl's response: |on|^2 / |off|^2 over [t0, t1], both renders with the same seed,
    so the string's own harmonics cancel and only the growl filter's shape remains."""
    a, b = int(t0 * SR), int(t1 * SR)
    w = np.hanning(b - a)
    s_on = np.abs(np.fft.rfft(mono(on)[a:b] * w)) ** 2
    s_off = np.abs(np.fft.rfft(mono(off)[a:b] * w)) ** 2
    f = np.fft.rfftfreq(b - a, 1 / SR)
    band = (f >= lo) & (f <= hi)
    m = band & (s_off > s_off[band].max() * 1e-4)
    h = s_on[m] / s_off[m]
    return float((h * f[m]).sum() / h.sum())


# ---- wobble (debug renders: channel 2 = w_eff, channel 3 = beat fraction) ----------------------------------------

BLOCK = 64  # one control block
WOBBLE_SEGMENTS = {"1/4@150": (0.6, 2.35), "1/8@150": (2.45, 3.95), "1/8T@150": (4.05, 5.55),
                   "1/16@150": (5.65, 6.45), "1/16@120": (6.6, 7.95)}


def _debug_blocks(x):
    """(times, w_eff, beat), one value per control block."""
    w, beat = x[::BLOCK, 2], x[::BLOCK, 3]
    return np.arange(len(w)) * BLOCK / SR, w, beat


def beat_wraps(x):
    """Times where the beat fraction drops, i.e. each new beat."""
    t, _, beat = _debug_blocks(x)
    return t[1:][np.diff(beat) < -0.5]


def wobble_rates(x):
    """LFO rate in Hz for each segment of wobble.json, from upward zero crossings of w_eff around its mean."""
    t, w, _ = _debug_blocks(x)
    out = {}
    for name, (a, b) in WOBBLE_SEGMENTS.items():
        s = (t >= a) & (t <= b)
        y, ts = w[s] - w[s].mean(), t[s]
        zc = ts[1:][(y[:-1] < 0) & (y[1:] >= 0)]
        out[name] = float((len(zc) - 1) / (zc[-1] - zc[0])) if len(zc) > 2 else float("nan")
    return out


def lfo_minima(x, after, spacing, floor=0.02, tol=0.1):
    """Minima of w_eff (below `floor`) after `after` that are followed by the next minimum `spacing` s later
    (+- tol), so the first entry is where an LFO with that period starts."""
    t, w, _ = _debug_blocks(x)
    idx = [i for i in range(1, len(w) - 1) if t[i] > after and w[i] <= w[i - 1] and w[i] < w[i + 1] and w[i] < floor]
    mins = t[idx]
    return [float(a) for a, b in zip(mins, mins[1:]) if abs((b - a) - spacing) <= tol * spacing]


def max_block_step(x, t0, t1):
    """Largest change of w_eff between consecutive control blocks in [t0, t1]: the LFO must be continuous."""
    t, w, _ = _debug_blocks(x)
    return float(np.abs(np.diff(w[(t > t0) & (t < t1)])).max())


def max_w_at_beats(x, t0, t1):
    """Largest |w_eff| at a beat wrap in [t0, t1]: the LFO is 0 on every beat when it is beat-locked."""
    t, w, _ = _debug_blocks(x)
    idx = [int(np.argmin(np.abs(t - b))) for b in beat_wraps(x) if t0 < b < t1]
    return float(np.max(np.abs(w[idx])))
