"""Gate G1 evidence: the engine's NRT metrics next to the reference engine's (reference/spike_analysis/calibration.json).

    .venv/bin/python -m tools.g1_metrics > docs/gates/G1/metrics.md

Each quantity is computed as reference/spike_analysis/electric_metrics.py computes it, on this engine's renders
(tools/nrt.render, seed 20261209)."""
import json

import numpy as np
from scipy.stats import spearmanr

from tests.sc.phrase_helpers import lagged_bend, tune_ops
from tools.audio_metrics import (chug_gaps_db, difference_db, growl_response_centroid, level_db, limiter_gr_db,
                                 loudness_lufs, max_block_step, max_w_at_beats, mute_drop_db, onset_ms,
                                 pitch_cents_error, pitch_track, retune_transient_db, segment_lufs,
                                 superposition_error_db, true_peak_dbtp, wobble_rates)
from tools.nrt import ROOT, render

CALIBRATION = ROOT / "reference" / "spike_analysis" / "calibration.json"
P = {"B": "electric_B_per_string", "A": "electric_A_one_amp", "C": "electric_C_brostep"}
PROBE = [(0.2, 39), (5.2, 48), (10.2, 60), (15.2, 72), (20.2, 84), (25.2, 92)]
FORCES = [0.1, 0.3, 0.6, 0.95]
MUTES = [(1.3, 39), (2.8, 60), (4.3, 80)]


def rows():
    """[(name, measured, reference)] for every gate-relevant number in calibration.json."""
    cal = json.loads(CALIBRATION.read_text())
    out = []

    def add(name, measured, reference):
        out.append((name, float(measured), float(reference)))

    for k, preset in P.items():
        x = render(preset, "full", "audition")
        add(f"{k}_audition_lufs", loudness_lufs(x), cal[f"{k}_audition_lufs"])
        add(f"{k}_audition_tp", true_peak_dbtp(x), cal[f"{k}_audition_tp"])
        solos = [render(preset, "raw", f"strum_solo_{i}") for i in range(5)]
        add(f"{k}_superposition_db", superposition_error_db(render(preset, "raw", "strum"), solos),
            cal[f"{k}_superposition_db"])
    gr = limiter_gr_db(render(P["B"], "full", "audition"), render(P["B"], "nolim", "audition"), delay=0.004)
    add("B_limiter_gr_p95_db", np.percentile(gr, 95), cal["B_limiter_gr_p95_db"])

    dry, full = render(P["B"], "dry", "probe"), render(P["B"], "full", "probe")
    for (t0, midi), ref in zip(PROBE, cal["B_probe"]):
        add(f"B_probe cents_dry midi{midi}", pitch_cents_error(dry, t0 + 0.3, t0 + 1.3, midi), ref["cents_dry"])
        add(f"B_probe drop_2s_db midi{midi}",
            level_db(full, t0, t0 + 0.3) - level_db(full, t0 + 1.95, t0 + 2.05, "mean"), ref["drop_2s_db"])
    notes = [segment_lufs(full, t0 + 0.05, t0 + 2.05) for t0, _ in PROBE]
    add("B_note_lufs_spread", max(notes) - min(notes), cal["B_note_lufs_spread"])
    add("B_onset_ms max", max(onset_ms(full, t0 + 0.001) for t0, _ in PROBE), max(cal["B_onset_ms"]))

    mute = render(P["B"], "dry", "mute")
    for t, midi in MUTES:
        add(f"B_mute_dry drop60 midi{midi}", mute_drop_db(mute, t, after=0.06), cal["B_mute_dry"][f"midi{midi}@{t}"]["drop60"])
    add("B_chug_gap_db_dry min", min(chug_gaps_db(mute, [5.0, 5.2, 5.4])), min(cal["B_chug_gap_db_dry"]))

    ret = render(P["B"], "dry", "retune")
    tunes = tune_ops("retune")
    add("B_retune_transient_db max", max(v for v in retune_transient_db(ret, [t for t, _ in tunes]) if v is not None),
        max(v for v in cal["B_retune_transient_db"] if v is not None))
    add("B_retune_land_cents max|.| (first 9)",
        max(abs(pitch_cents_error(ret, t + 0.06, t + 0.17, m)) for t, m in tunes[:9]),
        max(abs(v) for v in cal["B_retune_land_cents"][:9]))

    for k in ("B", "C"):
        dyn = render(P[k], "full", "dynamics")
        peaks = [level_db(dyn, 0.3 + 2 * i, 0.5 + 2 * i) for i in range(4)]
        later = [level_db(dyn, 1.25 + 2 * i, 1.35 + 2 * i, "mean") for i in range(4)]
        ref = cal[f"{k}_dynamics"]
        add(f"{k}_dynamics peak spread", peaks[-1] - peaks[0], ref[-1]["peak_db"] - ref[0]["peak_db"])
        add(f"{k}_dynamics 1 s spread", later[-1] - later[0], ref[-1]["at1s_db"] - ref[0]["at1s_db"])

    wh = render(P["B"], "dry", "whammy")
    t, m = pitch_track(wh, 0.4, 2.45, 200, 700, frame=2048, hop=128)
    err = 100 * (m - (72 + lagged_bend("whammy", t, lag=0.04)))
    ok = np.isfinite(err)
    ramp = ok & (t > 1.0) & (t < 1.65)
    rw = cal["B_whammy"]
    add("B_whammy steady_before_cents", np.median(err[ok & (t > 0.5) & (t < 0.95)]), rw["steady_before_cents"])
    add("B_whammy bottom_hold_cents", np.median(err[ok & (t > 1.7) & (t < 1.95)]), rw["bottom_hold_cents"])
    add("B_whammy ramp_max_abs_cents", np.abs(err[ramp]).max(), rw["ramp_max_abs_cents"])
    add("B_whammy new_pluck_while_bent_cents", pitch_cents_error(wh, 2.85, 3.5, 62), rw["new_pluck_while_bent_cents"])
    add("B_whammy after_release_cents", pitch_cents_error(wh, 3.75, 4.15, 67), rw["after_release_cents"])

    on, off = render(P["B"], "dry", "growl"), render(P["B"], "dry", "growl_off")
    cs = [growl_response_centroid(on, off, 0.86 + 0.3 * i, 1.1 + 0.3 * i) for i in range(11)]
    add("B_growl_spearman", spearmanr(range(11), cs)[0], cal["B_growl_spearman"])
    add("B_growl_ratio", cs[-1] / cs[0], cal["B_growl_ratio"])
    add("B_growl_mean_lu_vs_off", segment_lufs(on, 0.9, 3.9) - segment_lufs(off, 0.9, 3.9), cal["B_growl_mean_lu_vs_off"])
    add("B_growl_off_identical_db", difference_db(on, off, 4.45, 4.75), cal["B_growl_off_identical_db"])

    wob = render(P["B"], "debug", "wobble")
    for seg, hz in wobble_rates(wob).items():
        ref_key = seg.replace("@", " @")
        add(f"B_wobble_rate {seg}", hz, cal["B_wobble_rates"][ref_key]["measured_hz"])
    add("B_wobble_max_block_step", max_block_step(wob, 0.56, 7.98), cal["B_wobble_max_block_step"])
    add("B_wobble_w_at_beats_max", max_w_at_beats(wob, 0.6, 7.95), cal["B_wobble_w_at_beats_max"])
    return out


def markdown(table):
    lines = ["| Metric | This engine | Reference (calibration.json) | Difference |", "|---|---|---|---|"]
    lines += [f"| {name} | {m:.3f} | {r:.3f} | {m - r:+.3f} |" for name, m, r in table]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(markdown(rows()), end="")
