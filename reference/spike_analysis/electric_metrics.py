"""Calibration metrics for the electric voice (design-phase spike, rev 2).
Phase 1 ports these into tools/audio_metrics.py. Usage: python3 metrics.py <renders_dir> <phrases_dir> <out.json>
"""
import json, sys, pathlib
import numpy as np, soundfile as sf, librosa, pyloudnorm as pyln
from scipy.signal import butter, sosfilt, sosfiltfilt, resample_poly
from scipy.stats import spearmanr

R = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "renders")
PH = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "phrases")
OUT = pathlib.Path(sys.argv[3] if len(sys.argv) > 3 else "calibration.json")
SR = 48000
_cache = {}


def read(name):
    if name not in _cache:
        x, sr = sf.read(R / f"{name}.wav", always_2d=True); assert sr == SR; _cache[name] = x
    return _cache[name]


def mono(x): return x[:, :2].mean(axis=1)


def env_db(x, hop_ms=2.0):
    hop = int(SR * hop_ms / 1000)
    rms = librosa.feature.rms(y=mono(x), frame_length=hop * 4, hop_length=hop, center=True)[0]
    return 20 * np.log10(rms + 1e-12), np.arange(len(rms)) * hop / SR


def loudness_lufs(x): return float(pyln.Meter(SR).integrated_loudness(x[:, :2]))
def true_peak_dbtp(x): return float(20 * np.log10(np.abs(resample_poly(x[:, :2], 4, 1, axis=0)).max()))


def pitch_track(x, t0, t1, fmin, fmax, frame=4096, hop=256):
    a, b = int(t0 * SR), int(t1 * SR)
    f0, vf, _ = librosa.pyin(mono(x)[a:b], fmin=fmin, fmax=fmax, sr=SR, frame_length=frame, hop_length=hop, resolution=0.02, center=True)
    t = t0 + librosa.times_like(f0, sr=SR, hop_length=hop)
    return t, librosa.hz_to_midi(f0)


def pitch_cents_error(x, t0, t1, midi):
    f = librosa.midi_to_hz(midi)
    _, m = pitch_track(x, t0, t1, f / 1.6, f * 1.6)
    m = m[np.isfinite(m)]
    return float(100 * (np.median(m) - midi)) if len(m) else float("nan")


def level_db(x, t0, t1, mode="max"):
    d, t = env_db(x); s = (t >= t0) & (t <= t1)
    return float(d[s].max() if mode == "max" else d[s].mean())


def mute_drop_db(x, t_mute, after=0.06):
    return level_db(x, t_mute - 0.15, t_mute - 0.02) - level_db(x, t_mute + after, t_mute + after + 0.04)


def retune_transient_db(x, times, win=0.012):
    """HF (> 6 kHz) energy in [t-2 ms, t+12 ms] minus the louder of the 50 ms windows before and after: a click scores high,
    a note that simply got brighter or darker does not. Steps where the note is below -50 dBFS are skipped (None)."""
    sos = butter(4, 6000, "hp", fs=SR, output="sos"); h = sosfilt(sos, mono(x)); out = []
    r = lambda a, b: 20 * np.log10(np.sqrt(np.mean(h[int(a * SR):int(b * SR)] ** 2)) + 1e-12)
    for t in times:
        if level_db(x, t - 0.06, t - 0.01, "mean") < -50: out.append(None); continue
        out.append(float(r(t - 0.002, t + win) - max(r(t - 0.06, t - 0.01), r(t + 0.02, t + 0.07))))
    return out


def centroid(x, t0, t1):
    seg = mono(x)[int(t0 * SR):int(t1 * SR)]
    return float(librosa.feature.spectral_centroid(y=seg, sr=SR, n_fft=4096, hop_length=1024).mean())


def superposition_error_db(mix, solos, t0=0.45, t1=3.0):
    a, b = int(t0 * SR), int(t1 * SR)
    m = mix[a:b, :2]; s = sum(x[a:b, :2] for x in solos)
    return float(10 * np.log10(np.sum((m - s) ** 2) / np.sum(m ** 2) + 1e-30))


def phrase(name): return json.loads((PH / f"{name}.json").read_text())


res = {}

# ---------- loudness, peaks, limiter --------------------------------------------------------------
for k in "BAC":
    x = read(f"{k}_audition_full"); res[f"{k}_audition_lufs"] = loudness_lufs(x); res[f"{k}_audition_tp"] = true_peak_dbtp(x)
uns = [loudness_lufs(read(f"B_audition_unseeded{i}")) for i in (1, 2, 3)]
res["B_unseeded_lufs"] = uns
full, nolim = read("B_audition_full"), read("B_audition_nolim")
full = full[int(0.004 * SR):]; nolim = nolim[:len(full)]
hop = int(0.05 * SR); n = len(full) // hop
rf = np.sqrt((mono(full)[:n * hop].reshape(n, hop) ** 2).mean(1)); rn = np.sqrt((mono(nolim)[:n * hop].reshape(n, hop) ** 2).mean(1))
act = rn > 10 ** (-50 / 20)
gr = 20 * np.log10((rn[act] + 1e-12) / (rf[act] + 1e-12))
res["B_limiter_gr_max_db"] = float(gr.max()); res["B_limiter_gr_p95_db"] = float(np.percentile(gr, 95))
res["B_nolim_sample_peak_dbfs"] = float(20 * np.log10(np.abs(nolim[:, :2]).max()))

# ---------- pitch + sustain + note loudness (probe) ------------------------------------------------
pr = [(0.2, 39), (5.2, 48), (10.2, 60), (15.2, 72), (20.2, 84), (25.2, 92)]
for k in "BC":
    xf = read(f"{k}_probe_full"); xd = read("B_probe_dry") if k == "B" else None
    rows = []
    for t0, m in pr:
        row = {"midi": m, "cents_full": pitch_cents_error(xf, t0 + 0.3, t0 + 1.3, m)}
        if xd is not None: row["cents_dry"] = pitch_cents_error(xd, t0 + 0.3, t0 + 1.3, m)
        pk = level_db(xf, t0, t0 + 0.3)
        row["drop_2s_db"] = pk - level_db(xf, t0 + 1.95, t0 + 2.05, "mean")
        row["drop_4s_db"] = pk - level_db(xf, t0 + 3.95, t0 + 4.05, "mean")
        row["note_lufs"] = float(pyln.Meter(SR, block_size=0.4).integrated_loudness(xf[int((t0 + 0.05) * SR):int((t0 + 2.05) * SR), :2]))
        rows.append(row)
    res[f"{k}_probe"] = rows
    nl = [r["note_lufs"] for r in rows]; res[f"{k}_note_lufs_spread"] = float(max(nl) - min(nl))

def onset_ms(x, t0):
    d, tt = env_db(x, 0.25); s = (tt >= t0 - 0.01) & (tt <= t0 + 0.1); pk = d[s].max()
    return float(1000 * (tt[s][np.argmax(d[s] >= pk - 20)] - t0))
res["B_onset_ms"] = [onset_ms(read("B_probe_full"), t0 + 0.001) for t0, _ in pr]

# ---------- mute + chugs ---------------------------------------------------------------------------
for v in ("dry", "full"):
    x = read(f"B_mute_{v}")
    res[f"B_mute_{v}"] = {f"midi{m}@{t}": {"drop40": mute_drop_db(x, t, 0.04), "drop60": mute_drop_db(x, t, 0.06)} for t, m in [(1.3, 39), (2.8, 60), (4.3, 80)]}
    d, t = env_db(x)
    gaps = []
    for tc in [5.0, 5.2, 5.4]:                       # chug, then the gap before the next chug
        pk = d[(t >= tc) & (t <= tc + 0.1)].max(); gap = d[(t >= tc + 0.17) & (t <= tc + 0.199)].min(); gaps.append(float(pk - gap))
    res[f"B_chug_gap_db_{v}"] = gaps

# ---------- re-tune --------------------------------------------------------------------------------
x = read("B_retune_dry"); ph = phrase("retune")
tunes = [(e["t"], e["midi"]) for e in ph["events"] if e["op"] == "tune"]
res["B_retune_transient_db"] = retune_transient_db(x, [t for t, _ in tunes])
res["B_retune_land_cents"] = [pitch_cents_error(x, t + 0.06, t + 0.17, m) for t, m in tunes]

# ---------- dynamics (force) -----------------------------------------------------------------------
for k in "BC":
    x = read(f"{k}_dynamics_full"); rows = []
    for i, f in enumerate([0.1, 0.3, 0.6, 0.95]):
        t0 = 0.3 + 2 * i
        rows.append({"force": f, "peak_db": level_db(x, t0, t0 + 0.2), "at1s_db": level_db(x, t0 + 0.95, t0 + 1.05, "mean")})
    res[f"{k}_dynamics"] = rows

# ---------- superposition (amp per string keeps chords clean) --------------------------------------
for k in "BAC":
    res[f"{k}_superposition_db"] = superposition_error_db(read(f"{k}_strum_raw"), [read(f"{k}_strum_solo_{i}_raw") for i in range(5)])

# ---------- whammy ---------------------------------------------------------------------------------
x = read("B_whammy_dry")
t, m = pitch_track(x, 0.4, 2.45, 200, 700, frame=2048, hop=128)
ph = phrase("whammy"); bends = [(e["t"], e["st"]) for e in ph["events"] if e["op"] == "bend"]
bt = np.array([0.0] + [b[0] + 0.001 for b in bends]); bv = np.array([0.0] + [b[1] for b in bends])
def bend_at(tt):                                   # step-held control value, then Lag 0.04 s (60 dB time) -> tau 5.8 ms
    v = bv[np.searchsorted(bt, tt, side="right") - 1]; return v
tt = np.arange(0.4, 2.45, 1 / 750); raw = np.array([bend_at(q) for q in tt]); tau = 0.04 / 6.91
lag = np.zeros_like(raw); a = 1 - np.exp(-(1 / 750) / tau)
for i in range(1, len(raw)): lag[i] = lag[i - 1] + a * (raw[i] - lag[i - 1])
exp_m = 72 + np.interp(t, tt, lag)
ok = np.isfinite(m)
err = 100 * (m[ok] - exp_m[ok]); tm = t[ok]
res["B_whammy"] = {
    "steady_before_cents": float(np.median(err[(tm > 0.5) & (tm < 0.95)])),
    "bottom_hold_cents": float(np.median(err[(tm > 1.7) & (tm < 1.95)])),
    "after_return_cents": float(np.median(err[(tm > 2.36) & (tm < 2.44)])),
    "ramp_max_abs_cents": float(np.abs(err[(tm > 1.0) & (tm < 1.65)]).max()),
    "ramp_p90_abs_cents": float(np.percentile(np.abs(err[(tm > 1.0) & (tm < 1.65)]), 90)),
    "return_max_abs_cents": float(np.abs(err[(tm > 2.0) & (tm < 2.35)]).max()),
    "voiced_fraction": float(ok.mean()),
    "new_pluck_while_bent_cents": pitch_cents_error(x, 2.85, 3.5, 62),
    "after_release_cents": pitch_cents_error(x, 3.75, 4.15, 67)}

# ---------- growl ----------------------------------------------------------------------------------
def growl_response_centroid(on, off, t0, t1, lo=150, hi=4000):
    a, b = int(t0 * SR), int(t1 * SR); w = np.hanning(b - a)
    So = np.abs(np.fft.rfft(mono(on)[a:b] * w)) ** 2; Sf = np.abs(np.fft.rfft(mono(off)[a:b] * w)) ** 2; f = np.fft.rfftfreq(b - a, 1 / SR)
    band = (f >= lo) & (f <= hi); m = band & (Sf > Sf[band].max() * 1e-4)
    H = So[m] / Sf[m]; return float((H * f[m]).sum() / H.sum())
on, off = read("B_growl_dry"), read("B_growl_off_dry")
cs = [growl_response_centroid(on, off, 0.86 + 0.3 * i, 1.1 + 0.3 * i) for i in range(11)]
res["B_growl_response_centroids"] = cs
res["B_growl_spearman"] = float(spearmanr(np.arange(11), cs)[0]); res["B_growl_ratio"] = float(cs[-1] / cs[0])
mt = pyln.Meter(SR, block_size=0.2); seg = lambda x, a, b: x[int(a * SR):int(b * SR), :2]
steps = [mt.integrated_loudness(seg(on, 0.86 + 0.3 * i, 1.1 + 0.3 * i)) - mt.integrated_loudness(seg(off, 0.86 + 0.3 * i, 1.1 + 0.3 * i)) for i in range(11)]
res["B_growl_step_lu_vs_off"] = [float(v) for v in steps]
res["B_growl_mean_lu_vs_off"] = float(mt.integrated_loudness(seg(on, 0.9, 3.9)) - mt.integrated_loudness(seg(off, 0.9, 3.9)))
res["B_growl_off_identical_db"] = float(10 * np.log10(np.sum((seg(on, 4.45, 4.75) - seg(off, 4.45, 4.75)) ** 2) / np.sum(seg(off, 4.45, 4.75) ** 2) + 1e-30))

# ---------- wobble (debug channels: 2 = effective vowel w, 3 = beat fraction) ------------------------
x = read("B_wobble_debug"); ww, beat = x[:, 2], x[:, 3]
blk = 64; wk = ww[::blk]; bk = beat[::blk]; tk = np.arange(len(wk)) * blk / SR
wraps = tk[1:][np.diff(bk) < -0.5]
res["B_beat_wraps_first"] = [float(v) for v in wraps[:24]]
segs = {"1/4 @150": (0.6, 2.35, 2.5), "1/8 @150": (2.45, 3.95, 5.0), "1/8T @150": (4.05, 5.55, 7.5), "1/16 @150": (5.65, 6.45, 10.0), "1/16 @120": (6.6, 7.95, 8.0)}
rates = {}
for name, (a, b, expect) in segs.items():
    s = (tk >= a) & (tk <= b); y = wk[s] - wk[s].mean(); tt_ = tk[s]
    zc = tt_[1:][(y[:-1] < 0) & (y[1:] >= 0)]
    rates[name] = {"expected_hz": expect, "measured_hz": float((len(zc) - 1) / (zc[-1] - zc[0])) if len(zc) > 2 else float("nan")}
res["B_wobble_rates"] = rates
on = (tk > 0.56) & (tk < 7.98)
res["B_wobble_max_block_step"] = float(np.abs(np.diff(wk[on])).max())
# value of w at every beat wrap while on (phase lock: the LFO is 0 at each beat)
idx = [np.argmin(np.abs(tk - w)) for w in wraps if 0.6 < w < 7.95]
res["B_wobble_w_at_beats_max"] = float(np.max(np.abs(wk[idx])))
# where did each requested change land? first LFO minimum spacing change after the request
def first_change(req, old_hz, new_hz):
    s = (tk > req) & (tk < req + 0.9); y = wk[s]; tt_ = tk[s]
    mins = [tt_[i] for i in range(1, len(y) - 1) if y[i] <= y[i - 1] and y[i] < y[i + 1] and y[i] < 0.02]
    return [float(v) for v in mins[:4]]
res["B_wobble_minima_after_requests"] = {str(r): first_change(r, 0, 0) for r in (2.131, 3.711, 5.371)}

OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1)[:6000])
