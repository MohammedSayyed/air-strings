"""G1 live evidence: ping RTT, scsynth command latency, CPU at 24 and 48 voices, voice lifetime, and the live
recording of the audition phrase. Run from the repo root (plays through the default output):

    .venv/bin/python -m docs.gates.G1.live_evidence > docs/gates/G1/live_evidence.txt
"""
import time

import numpy as np

from tests.sc.conftest import Engine
from tools.nrt import PHRASES, ROOT
from tools.osc_phrase import play

OUT = ROOT / "docs" / "gates" / "G1"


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
        e.record(OUT / "live_electric_B.wav")
        play(PHRASES / "audition.json", preset="electric_B_per_string")
        e.sync()
        time.sleep(1.0)
        e.stop()
        print("live recording: docs/gates/G1/live_electric_B.wav (audition.json, preset B, live engine)")
    finally:
        e.close()


if __name__ == "__main__":
    main()
