"""G1 timing diagnosis: where live events lose their timing. Plays mute.json at the live engine with
tools/osc_phrase.play (every event in a bundle stamped with its phrase time, sent `latency` ahead; DEC-23), records
the output from the phrase's t = 0 to the sample, and splits every pluck's and mute's error into layers:

    python   ms the send left late (osc_phrase's sleep woke late; macOS timer coalescing)
    sclang   ms from the send to sclang's handler (AS_RX, /as/test/timing)
    audio    ms the event sounds later than in the offline render of the same phrase (0 = exactly the reference)
    server   latency 0 only: audio - python - sclang, what scsynth's command path added

It also prints every `late` scsynth reported (a stamped bundle that reached the server after its stamp, by how much),
and the machine during the takes: load average, Low Power Mode, the busiest processes, and the /as/test/sync (through
scsynth) and /as/ping (sclang only) round trips, sampled every 100 ms. Run from the repo root (plays out loud):

    .venv/bin/python -m docs.gates.G1.timing_diagnosis <latency_ms> > docs/gates/G1/timing_diagnosis_<latency_ms>ms.txt
"""
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np

from tests.sc.conftest import Engine
from tools import nrt
from tools.audio_metrics import cliffs, onsets
from tools.nrt import PHRASES, ROOT
from tools.osc_phrase import play

OUT = ROOT / "out" / "timing"
TAKES = 3
LEAD = 1.0          # s from now to the phrase's t = 0: the engine prepares the recording file first
B = "electric_B_per_string"
OPS = {"/as/string/pluck": "pluck", "/as/string/mute": "mute"}


def pct(v):
    v = np.abs(np.array([u for u in v if u is not None], dtype=float))
    return f"p50 {np.percentile(v, 50):6.1f}  p95 {np.percentile(v, 95):6.1f}  max {v.max():6.1f}" if len(v) else "-"


def edges(x, ops):
    """Time of each pluck (onset) and mute (cliff) in phrase order; None for all if a count is off (events merged)."""
    found = {"pluck": onsets(x), "mute": cliffs(x)}
    if any(len(found[op]) != ops.count(op) for op in found):
        print(f"# take: found {({op: len(v) for op, v in found.items()})} edges, phrase has "
              f"{({op: ops.count(op) for op in found})}: some events merged")
        return [None] * len(ops)
    it = {op: iter(v) for op, v in found.items()}
    return [next(it[op]) for op in ops]


def machine_sampler(stop, load, procs):
    while not stop.is_set():
        load.append(os.getloadavg()[0])
        if len(load) == 6:
            procs.append(subprocess.run(["ps", "-Aceo", "pid,%cpu,comm", "-r"], capture_output=True, text=True).stdout
                         .splitlines()[:9])
        stop.wait(0.5)


def rtt_prober(e, stop, sync, ping):
    i = 0
    while not stop.is_set():
        t0 = time.perf_counter()
        e.sync()
        sync.append((time.perf_counter() - t0) * 1000)
        t0 = time.perf_counter()
        e.request("/as/ping", i, reply="/as/pong")
        ping.append((time.perf_counter() - t0) * 1000)
        i += 1
        stop.wait(0.1)


def main(latency):
    OUT.mkdir(parents=True, exist_ok=True)
    lpm = [ln.split()[-1] for ln in subprocess.run(["pmset", "-g"], capture_output=True, text=True).stdout.splitlines()
           if "lowpowermode" in ln]
    print(f"latency {latency * 1000:.0f} ms, mute.json x {TAKES}; Low Power Mode {lpm[0] if lpm else '?'}")
    ref = nrt.render(B, "full", "mute", nrt.TEST_SEED)
    e = Engine()
    rows, lates, sync, ping, load, procs = [], [], [], [], [], []
    try:
        for take in range(TAKES):
            e.reset()
            e.send("/as/test/timing", 1)
            n_lines = len(e.proc.lines)
            stop = threading.Event()
            threads = [threading.Thread(target=machine_sampler, args=(stop, load, procs)),
                       threading.Thread(target=rtt_prober, args=(e, stop, sync, ping))]
            at = time.time() + LEAD
            e.record(OUT / f"take{take}_{latency * 1000:.0f}ms.wav", at=at)
            for th in threads:
                th.start()
            log = play(PHRASES / "mute.json", start=at, latency=latency)
            stop.set()
            for th in threads:
                th.join()
            e.sync()
            x = e.stop()
            e.send("/as/test/timing", 0)
            time.sleep(0.2)
            lines = list(e.proc.lines)[n_lines:]
            rx = [float(ln.split()[2]) for ln in lines if ln.startswith("AS_RX /as/string/")]
            lates += [float(ln.split()[1]) * 1000 for ln in lines if ln.startswith("late ")]
            kept = [(t, OPS[a], late, r) for (t, a, late), r in zip(log, rx) if a in OPS]
            ops = [op for _, op, _, _ in kept]
            live, perfect = edges(x, ops), edges(ref, ops)
            for (t, op, late, r), lv, pf in zip(kept, live, perfect):
                sc = r + latency * 1000 - late
                au = None if lv is None else (lv - pf) * 1000
                server = au - late - sc if au is not None and latency == 0 else None
                rows.append((take, t, op, late, sc, au, server))
    finally:
        e.close()

    f = (lambda v: f"{v:7.1f}" if v is not None else "      -")
    print(f"\n{'take':>4} {'t':>6} {'op':<6} {'python':>7} {'sclang':>7} {'audio':>7} {'server':>7}   (ms)")
    for take, t, op, late, sc, au, server in rows:
        print(f"{take:>4} {t:6.2f} {op:<6} {late:7.1f} {sc:7.1f} {f(au)} {f(server)}")
    print("\n|value| per layer over plucks and mutes (ms):")
    for i, name in ((3, "python"), (4, "sclang"), (5, "audio"), (6, "server")):
        print(f"  {name:<7} {pct([r[i] for r in rows])}")
    print(f"\nscsynth reported {len(lates)} stamped bundles late (ms past their stamp): "
          f"{', '.join(f'{v:.0f}' for v in lates) or 'none'}")
    print(f"during the takes: /as/test/sync RTT (through scsynth) {pct(sync)}  n={len(sync)}")
    print(f"                  /as/ping RTT (sclang only)          {pct(ping)}  n={len(ping)}")
    print(f"                  load average (1 min) {min(load):.1f} .. {max(load):.1f}")
    print("busiest processes, mid-take (ps %cpu):")
    for line in procs[0][1:] if procs else []:
        print("   ", line.strip())


if __name__ == "__main__":
    main(float(sys.argv[1]) / 1000)
