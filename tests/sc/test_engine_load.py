"""PRD Phase 1 Task 1.4: CPU, robustness and voice lifetime on the live engine (P1-R12, P1-R13).
CPU is scsynth's own avgCPU (DSP time per audio buffer). Plays through the default output: keep the volume low."""
import random
import time

import pytest

PROBE_MIDI = [39, 48, 60, 72, 84, 92]


def ring(engine, n):
    """n strings spread over midi 39-92, all plucked within 0.5 s; returns once the server has them."""
    for i in range(1, n + 1):
        engine.send("/as/string/new", i, 39.0 + (92 - 39) * (i - 1) / max(1, n - 1), 0.0, 0.3)
    for i in range(1, n + 1):
        engine.send("/as/string/pluck", i, 0.2, 0.9)
        time.sleep(0.5 / n)
    engine.sync()


def test_24_voices_under_35pct_cpu(fresh):
    ring(fresh, 24)
    time.sleep(1.0)
    avg, _, voices, _ = fresh.stats()
    assert voices == 24 and avg < 35


def test_48_voices_under_50pct_cpu(fresh):
    ring(fresh, 48)
    time.sleep(1.0)
    avg, _, voices, _ = fresh.stats()
    assert voices == 48 and avg < 50


def test_flood_500_msgs_no_crash(fresh):
    rnd = random.Random(20261209)
    for i in range(1, 41):
        fresh.send("/as/string/new", i, float(rnd.randint(39, 92)), 0.0, 0.3)
    m = fresh.mark()
    t0 = time.monotonic()
    for k in range(500):
        sid, kind = rnd.randint(1, 40), k % 7
        if kind == 0:
            fresh.send("/as/string/pluck", sid, rnd.random(), rnd.random())
        elif kind == 1:
            fresh.send("/as/string/tune", sid, float(rnd.randint(39, 92)))
        elif kind == 2:
            fresh.send("/as/string/mute", sid, 0.035)
        elif kind == 3:
            fresh.send("/as/bend", rnd.uniform(-12, 2))
        elif kind == 4:
            fresh.send("/as/growl", rnd.random(), rnd.random())
        elif kind == 5:
            fresh.send("/as/wobble", rnd.randint(0, 1), rnd.randint(1, 4))
        else:
            fresh.send("/as/string/pan", sid, rnd.uniform(-1, 1))
        time.sleep(max(0.0, t0 + (k + 1) / 500 - time.monotonic()))
    t_ping = time.monotonic()
    assert fresh.request("/as/ping", 77, reply="/as/pong") == [77]
    assert time.monotonic() - t_ping < 0.05                            # sclang answers at once
    assert fresh.errors(m) == []
    assert fresh.stats()[2] <= 48                                      # the voice cap holds


@pytest.mark.slow
def test_voices_free_after_decay(fresh):                               # P1-R13: 0 voices within 20 s
    for i, midi in enumerate(PROBE_MIDI, start=1):
        fresh.send("/as/string/new", i, float(midi), 0.0, 0.3)
        fresh.send("/as/string/pluck", i, 0.2, 0.9)
    fresh.sync()
    t0 = time.monotonic()
    while fresh.stats()[2] > 0 and time.monotonic() - t0 < 20:
        time.sleep(0.5)
    assert fresh.stats()[2] == 0
