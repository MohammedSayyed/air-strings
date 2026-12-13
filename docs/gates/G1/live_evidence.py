"""G1 live evidence: ping RTT, scsynth command latency, CPU at 24 and 48 voices, voice lifetime, and the live
recording of the audition phrase. Run from the repo root (plays through the default output):

    .venv/bin/python -m docs.gates.G1.live_evidence > docs/gates/G1/live_evidence.txt
"""
import time

import numpy as np

from tests.sc.conftest import Engine
from tools import nrt
from tools.audio_metrics import chug_gaps_db, loudness_lufs, onsets, pitch_cents_error, true_peak_dbtp
from tools.nrt import PHRASES, ROOT
from tools.osc_phrase import LATENCY, play

OUT = ROOT / "docs" / "gates" / "G1"
CHUGS = [[1.5, 1.7, 1.9, 2.1], [3.1, 3.3]]   # audition.json: string 1 plucked, muted 0.11 s later, re-plucked 0.2 s on


def pct(v):
    v = np.array(v)
    return f"avg {v.mean():.2f}  p50 {np.percentile(v, 50):.2f}  p95 {np.percentile(v, 95):.2f}  max {v.max():.2f}"


def main():
    e = Engine()
    try:
        e.reset()
        ping = []
        for i in range(50):
            t0 = time.perf_counter()
            e.request("/as/ping", i, reply="/as/pong")
            ping.append((time.perf_counter() - t0) * 1000)
            time.sleep(0.02)
        print(f"/as/ping RTT ms (50, sclang only): {pct(ping)}")
        sync = []
        for i in range(50):
            t0 = time.perf_counter()
            e.sync()
            sync.append((time.perf_counter() - t0) * 1000)
            time.sleep(0.02)
        print(f"/as/test/sync RTT ms (50, through scsynth): {pct(sync)}")

        for n in (24, 48):
            e.reset()
            for i in range(1, n + 1):
                e.send("/as/string/new", i, 39.0 + 53.0 * (i - 1) / (n - 1), 0.0, 0.3)
            for i in range(1, n + 1):
                e.send("/as/string/pluck", i, 0.2, 0.9)
                time.sleep(0.5 / n)
            e.sync()
            time.sleep(1.0)
            avg, peak, voices, strings = e.stats()
            print(f"/as/stats with {n} ringing voices: avgCPU {avg:.1f} %  peakCPU {peak:.1f} %  voices {voices}  strings {strings}")

        e.reset()
        for i, midi in enumerate((39, 48, 60, 72, 84, 92), start=1):
            e.send("/as/string/new", i, float(midi), 0.0, 0.3)
            e.send("/as/string/pluck", i, 0.2, 0.9)
        e.sync()
        t0 = time.monotonic()
        while e.stats()[2] > 0 and time.monotonic() - t0 < 30:
            time.sleep(0.1)
        print(f"voice lifetime: six probe notes -> 0 voices after {time.monotonic() - t0:.1f} s")

        e.reset()
        n_lines = len(e.proc.lines)
        m = e.mark()
        at = time.time() + 1.0
        e.record(OUT / "live_electric_B.wav", at=at)          # sample 0 = the phrase's t = 0 (DEC-23)
        play(PHRASES / "audition.json", preset="electric_B_per_string", start=at)
        e.sync()
        time.sleep(1.0)
        x = e.stop()
        lates = [ln.split()[1] for ln in list(e.proc.lines)[n_lines:] if ln.startswith("late ")]
        ref = nrt.render("electric_B_per_string", "full", "audition", nrt.TEST_SEED)
        print("live recording: docs/gates/G1/live_electric_B.wav (audition.json, preset B, live engine, stamped "
              f"{LATENCY * 1000:.0f} ms)")
        print(f"  /as/error during the take: {e.errors(m) or 'none'}")
        print(f"  scsynth late bundles: {', '.join(f'{float(v) * 1000:.0f} ms' for v in lates) or 'none'}")
        print(f"  first onset {onsets(x)[0]:.3f} s (offline render {onsets(ref)[0]:.3f} s); pitch over 0.3-1.2 s: "
              f"E♭2 {pitch_cents_error(x, 0.3, 1.2, 39):+.1f} cents")
        for chugs in CHUGS:
            print(f"  chug gaps at {chugs}: live {[round(g, 1) for g in chug_gaps_db(x, chugs)]} dB, "
                  f"offline {[round(g, 1) for g in chug_gaps_db(ref, chugs)]} dB")
        print(f"  loudness {loudness_lufs(x):.2f} LUFS, true peak {true_peak_dbtp(x):.2f} dBTP")
    finally:
        e.close()


if __name__ == "__main__":
    main()
