"""PRD Phase 1 Task 1.3: the live engine over OSC protocol v1 (Appendix B), plus the plan's Review Focus tests.
These play through the default audio output: keep the volume low.

Latency-tolerant (COBRA, 2026-12-09): on a loaded Mac scsynth can process a command hundreds of ms late, and the
reply that confirms it can lag as much, so Python's clock cannot say where an event lands in a recording. The tests
therefore (1) wait for the engine to confirm a change (/as/test/sync, or the fx_state that shows it) before
measuring, and (2) find events in the audio itself (a held note, a cliff in the level) instead of at Python times.
The PRD's thresholds are unchanged. Latency itself is measured for the G1 report, on a quiet machine."""
import math
import socket
import subprocess
import time

import librosa
import numpy as np
import pytest
from pythonosc.osc_message_builder import OscMessageBuilder

from tools.audio_metrics import SR, env_db, pitch_track, retune_transient_db

B, C = "electric_B_per_string", "electric_C_brostep"
HOLD = 0.2          # s a note must be held to count as "found"
TOL_CENTS = 10


def peak_dbfs(w):
    return 20 * np.log10(np.abs(w[:, :2]).max() + 1e-12)


def note_start(x, midi, after=0.0, hold=HOLD, tol=TOL_CENTS):
    """Start time of the first stretch >= `hold` s, after `after`, where the pitch sits within `tol` cents of `midi`
    (None if there is none). Pitch from pYIN over the whole recording, as audio_metrics.pitch_track."""
    f = librosa.midi_to_hz(midi)
    t, m = pitch_track(x, after, len(x) / SR, f / 1.6, f * 1.6)
    ok = np.abs(100 * (m - midi)) <= tol            # NaN (unvoiced) compares False
    need = int(hold / (t[1] - t[0]))
    run = 0
    for i, good in enumerate(ok):
        run = run + 1 if good else 0
        if run >= need:
            return float(t[i - need + 1])
    return None


def onset(x, floor_db=-40):
    """First time the level rises above floor_db."""
    d, t = env_db(x)
    return float(t[np.argmax(d > floor_db)])


def cliff(x, after, drop_db=6, within=0.02):
    """First time after `after` where the level falls by `drop_db` within `within` s: a mute or a choke, never the
    string's own decay (a few dB per second)."""
    d, t = env_db(x)
    lag = int(within / (t[1] - t[0]))
    for i in range(lag, len(d)):
        if t[i] > after and d[i] < d[i - lag] - drop_db:
            return float(t[i - lag])
    return None


def lfo_error(states, div):
    """Largest |w_eff - LFO(beat)| over fx_state args [w_eff, depth, bend, beat]. Each message samples w_eff and beat
    in the same control block, so a beat-locked LFO with `div` per beat matches exactly (DEC-14)."""
    ph = (np.array([s[3] for s in states]) * div) % 1
    return float(np.max(np.abs(np.array([s[0] for s in states]) - (1 - np.abs(2 * ph - 1)) ** 1.5)))


def beat_step(states):
    """Mean beat advance per fx_state message: proportional to the tempo and independent of arrival times. The server
    sends every 12 or 13 control blocks alternately (60 Hz does not divide 750 Hz), so the mean, not the median."""
    b = np.array([s[3] for s in states])
    d = np.diff(b)
    return float(np.sum(np.where(d < 0, d + 1, d)) / len(d))


def fx_rate(states, bpm=150):
    """fx_state messages per second of server time: the beat field says how much audio time passed (beats * 60 / bpm),
    so arrival bursts on a loaded machine do not matter."""
    b = np.array([s[3] for s in states])
    d = np.diff(b)
    beats = float(np.sum(np.where(d < 0, d + 1, d)))
    return (len(states) - 1) / (beats * 60 / bpm)


def fx_states(engine, seconds):
    return [args for _, args in engine.collect("/as/fx_state", seconds)]


def pluck_and_ring(engine, seconds):
    """Wait until the server has the commands sent so far, then let them ring `seconds` of audio."""
    engine.sync()
    time.sleep(seconds)


def test_ready_sent_on_boot(engine):                                   # P1-R01: unsolicited at boot
    assert engine.msgs[0][1] == "/as/ready" and engine.msgs[0][2] == [2, B, 48000]


def test_hello_gets_ready(fresh):                                      # sclang answers itself: PRD's 1 s holds
    assert fresh.request("/as/hello", 2, reply="/as/ready", timeout=1.0) == [2, B, 48000]


def test_engine_opens_no_audio_input(engine):
    """The engine never uses an input. Opening one can stop scsynth booting when the input runs at another rate
    than the output (a Bluetooth headset's mic: "Mismatched sample rates ... set the number of input channels to
    0"), and asks for microphone permission. scsynth still lists the default input device; -i 0 is what counts."""
    pids = subprocess.run(["pgrep", "-P", str(engine.proc.pid), "scsynth"], capture_output=True, text=True).stdout.split()
    assert len(pids) == 1
    args = subprocess.run(["ps", "-o", "args=", "-p", pids[0]], capture_output=True, text=True).stdout.split()
    assert args[args.index("-i") + 1] == "0"


def lan_address():
    """This Mac's LAN address, or None. connect() on UDP sends nothing; it only picks the outgoing interface."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))                                 # TEST-NET-1: never routed anywhere
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith("127.") else ip


def test_messages_from_other_hosts_are_ignored(fresh):
    """Appendix B is localhost only, but sclang listens on every interface: anything on the LAN could play the
    instrument or, with AS_TEST=1, record to any path. Sent from this Mac's LAN address, a message must be dropped."""
    ip = lan_address()
    if ip is None:
        pytest.skip("no LAN interface")
    msg = OscMessageBuilder("/as/string/new")
    for v in (99, 60.0, 0.0, 0.3):
        msg.add_arg(v)
    log_before = len(fresh.log())
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind((ip, 0))
        s.sendto(msg.build().dgram, (ip, 57120))
    time.sleep(0.5)
    if "AS_REMOTE_MSG" not in fresh.log()[log_before:]:
        pytest.skip("this machine never delivers LAN-sourced packets to sclang (filtered before it), so nothing to drop")
    assert fresh.stats()[3] == 0


def test_pluck_produces_sound(fresh, tmp_path):
    fresh.record(tmp_path / "pluck.wav")
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.8)
    pluck_and_ring(fresh, 1.0)
    assert peak_dbfs(fresh.stop()) > -30


def test_new_is_silent(fresh, tmp_path):
    fresh.record(tmp_path / "new.wav")
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    pluck_and_ring(fresh, 0.5)
    assert peak_dbfs(fresh.stop()) < -80


def test_tune_retunes_ringing_voice(fresh, tmp_path):
    fresh.send("/as/param", "room_mix", 0.0)
    fresh.record(tmp_path / "tune.wav")
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.9)
    pluck_and_ring(fresh, 0.6)
    fresh.send("/as/string/tune", 1, 63.0)
    pluck_and_ring(fresh, 0.8)
    w = fresh.stop()
    t60 = note_start(w, 60)
    assert t60 is not None
    t63 = note_start(w, 63, after=t60)
    assert t63 is not None                                             # 60 held, then 63 held
    # no second onset: no pick-like burst above 6 kHz anywhere after the attack (retune_transient_db, as in NRT)
    scan = list(np.arange(onset(w) + 0.15, len(w) / SR - 0.1, 0.005))
    assert max(v for v in retune_transient_db(w, scan) if v is not None) <= 3.0


def test_mute_silences(fresh, tmp_path):
    fresh.send("/as/param", "room_mix", 0.0)
    fresh.record(tmp_path / "mute.wav")
    fresh.send("/as/string/new", 1, 48.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.9)
    pluck_and_ring(fresh, 0.6)
    fresh.send("/as/string/mute", 1, 0.035)
    pluck_and_ring(fresh, 0.4)
    w = fresh.stop()
    t_mute = cliff(w, after=onset(w) + 0.1)
    assert t_mute is not None
    d, t = env_db(w)
    before = d[(t >= t_mute - 0.15) & (t <= t_mute - 0.02)].max()
    assert before - d[(t >= t_mute + 0.06) & (t <= t_mute + 0.10)].max() >= 40   # >= 40 dB down 60 ms later


def test_repluck_chokes_previous(fresh):
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.8)
    pluck_and_ring(fresh, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.8)
    pluck_and_ring(fresh, 0.1)
    assert fresh.stats()[2] == 1


def test_unknown_string_id_reports_error(fresh):
    assert "999" in fresh.request("/as/string/pluck", 999, 0.2, 0.5, reply="/as/error")[0]


def test_nan_args_rejected(fresh):
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    assert fresh.request("/as/string/pluck", 1, 0.2, math.nan, reply="/as/error")
    assert fresh.request("/as/ping", 5, reply="/as/pong") == [5]


def test_param_unknown_key_errors(fresh):
    assert "body_wet" in fresh.request("/as/param", "body_wet", 1.0, reply="/as/error")[0]


def test_preset_switch(fresh):
    fresh.send("/as/preset", C)
    assert fresh.request("/as/hello", 2, reply="/as/ready") == [2, C, 48000]


def test_unknown_preset_errors(fresh):
    assert "electric_D" in fresh.request("/as/preset", "electric_D", reply="/as/error")[0]


def test_preset_switch_keeps_expression(fresh):
    step150 = beat_step(fx_states(fresh, 1.0))
    fresh.send("/as/growl", 1.0, 0.4)
    fresh.send("/as/wobble", 1, 2)
    fresh.send("/as/tempo", 120.0)
    fresh.send("/as/bend", -3.0)
    fresh.fx_until(lambda a: a[1] >= 0.95 and abs(a[2] + 3) <= 0.01)
    fresh.send("/as/preset", C)
    fresh.sync()
    time.sleep(0.6)                                                    # the beat clock restarts with the new FX
    states = fx_states(fresh, 1.5)
    assert states[-1][1] >= 0.95 and abs(states[-1][2] + 3.0) <= 0.01  # depth, bend
    assert lfo_error(states, 2) <= 0.01                                # wobble on, 1/8, beat-locked
    assert abs(beat_step(states) / step150 - 120 / 150) <= 0.02        # tempo 120


def test_bend_bends_all_ringing_voices(fresh, tmp_path):
    fresh.send("/as/param", "room_mix", 0.0)
    fresh.record(tmp_path / "bend.wav")
    fresh.send("/as/string/new", 1, 60.0, -1.0, 0.3)                   # hard left / hard right: one note per channel
    fresh.send("/as/string/new", 2, 67.0, 1.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.9)
    fresh.send("/as/string/pluck", 2, 0.2, 0.9)
    pluck_and_ring(fresh, 0.5)
    fresh.send("/as/bend", -2.0)
    fresh.fx_until(lambda a: abs(a[2] + 2) <= 0.01)
    pluck_and_ring(fresh, 0.6)
    fresh.send("/as/string/new", 3, 72.0, 0.0, 0.3)
    fresh.send("/as/string/mute", 1, 0.035)
    fresh.send("/as/string/mute", 2, 0.035)
    pluck_and_ring(fresh, 0.1)
    fresh.send("/as/string/pluck", 3, 0.2, 0.9)
    pluck_and_ring(fresh, 0.7)
    w = fresh.stop()
    left, right = w[:, :1], w[:, 1:2]
    t60, t67 = note_start(left, 60), note_start(right, 67)
    assert t60 is not None and t67 is not None
    t58, t65 = note_start(left, 58, after=t60), note_start(right, 65, after=t67)
    assert t58 is not None and t65 is not None                         # both ringing voices bent -200 c
    assert note_start(left, 70, after=t58) is not None                 # a new pluck at 72 starts bent: 70


def test_bend_and_tempo_clamp(fresh, tmp_path):
    fresh.send("/as/param", "room_mix", 0.0)
    fresh.record(tmp_path / "clamp.wav")
    fresh.send("/as/string/new", 1, 72.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.9)
    pluck_and_ring(fresh, 0.4)
    fresh.send("/as/bend", -30.0)
    assert fresh.fx_until(lambda a: a[2] < -1)[2] == -12              # clamped
    pluck_and_ring(fresh, 0.6)
    w = fresh.stop()
    t72 = note_start(w, 72)
    assert t72 is not None and note_start(w, 60, after=t72) is not None   # -1200 c, not -3000
    step150 = beat_step(fx_states(fresh, 1.0))
    fresh.send("/as/tempo", 500.0)
    fresh.sync()
    time.sleep(0.3)
    assert abs(beat_step(fx_states(fresh, 1.0)) / step150 - 200 / 150) <= 0.02   # clamped to 200 BPM


def test_fx_state_streams_at_60hz(fresh):
    assert 55 <= fx_rate(fx_states(fresh, 3.0)) <= 65
    fresh.send("/as/param", "fx_reply", 0.0)
    fresh.sync()
    time.sleep(2.0)                                                    # late replies drain
    assert fresh.collect("/as/fx_state", 1.0) == []


def test_level_reply_streams_when_enabled(fresh):
    assert fresh.collect("/as/level", 0.5) == []                       # off by default
    fresh.send("/as/param", "level_reply", 1.0)
    fresh.sync()
    time.sleep(1.0)
    m = fresh.mark()
    time.sleep(3.0)
    got = fresh.msgs[m:]
    fx = [args for _, a, args in got if a == "/as/fx_state"]
    n_level = sum(1 for _, a, _ in got if a == "/as/level")
    # both streams leave the same FX synth through the same reply path, so their count ratio ignores bursts
    assert 25 <= n_level / len(fx) * fx_rate(fx) <= 35


def test_growl_and_wobble_reach_fx(fresh):
    fresh.send("/as/growl", 1.0, 0.3)
    assert fresh.fx_until(lambda a: a[1] >= 0.95 and abs(a[0] - 0.3) <= 0.02)
    step150 = beat_step(fx_states(fresh, 1.0))
    fresh.send("/as/wobble", 1, 2)
    fresh.sync()
    time.sleep(0.5)                                                    # the 1/8 rate starts on the next beat
    states = fx_states(fresh, 1.5)
    assert lfo_error(states, 2) <= 0.01                                # 1/8 = minima 0.2 s apart at 150, 0 on each beat
    assert abs(beat_step(states) / step150 - 1) <= 0.02                # the tempo is untouched


def test_voice_cap_steals(fresh):
    m = fresh.mark()
    log_before = len(fresh.log())
    for i in range(1, 61):
        fresh.send("/as/string/new", i, 39.0 + (i % 50), 0.0, 0.3)
    for i in range(1, 61):
        fresh.send("/as/string/pluck", i, 0.2, 0.8)
        time.sleep(0.5 / 60)
    pluck_and_ring(fresh, 0.1)
    assert fresh.stats()[2] <= 48
    assert fresh.errors(m) == []
    assert "FAILURE" not in fresh.log()[log_before:]


def test_all_free_forgets_strings(fresh):
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    fresh.send("/as/string/new", 2, 62.0, 0.0, 0.3)
    assert fresh.stats()[3] == 2
    fresh.send("/as/all/free")
    assert fresh.stats()[3] == 0
    assert "unknown id 1" in fresh.request("/as/string/pluck", 1, 0.2, 0.5, reply="/as/error")[0]


def test_osc_phrase_plays_a_phrase(fresh, tmp_path):                   # tools/osc_phrase.py (Task 1.5 uses it)
    import json
    from tools.osc_phrase import play
    phrase = {"name": "t", "duration": 0.6, "events": [
        {"t": 0.0, "op": "new", "string": 4, "midi": 64, "pan": 0.0},
        {"t": 0.05, "op": "pluck", "string": 4, "pos": 0.2, "force": 0.8},
        {"t": 0.1, "op": "bend", "st": -1.0},
        {"t": 0.15, "op": "growl", "depth": 1.0, "w": 0.5}]}
    path = tmp_path / "t.json"
    path.write_text(json.dumps(phrase))
    fresh.record(tmp_path / "phrase.wav")
    play(path, preset=C)
    pluck_and_ring(fresh, 0.3)
    assert peak_dbfs(fresh.stop()) > -30
    assert fresh.request("/as/hello", 2, reply="/as/ready")[1] == C
    assert fresh.fx_until(lambda a: abs(a[2] + 1) <= 0.01 and a[1] >= 0.95)
    assert fresh.stats()[3] == 1


def test_timing_log_reports_when_commands_reach_sclang(fresh):        # /as/test/timing: per-command arrival lag
    fresh.send("/as/test/timing", 1)
    fresh.send_at(time.time(), "/as/ping", 7)
    fresh.request("/as/ping", 8, reply="/as/pong")    # sclang handles messages in order: 7 is in too
    line = fresh.wait_log("AS_RX /as/ping")[0]
    lag_ms = float(line.split()[2])
    assert -2.0 <= lag_ms < 15000      # ms from the bundle's timetag (its send time) to sclang
    fresh.send("/as/test/timing", 0)
    fresh.send_at(time.time(), "/as/ping", 9)
    fresh.request("/as/ping", 10, reply="/as/pong")
    time.sleep(0.2)
    assert len(fresh.wait_log("AS_RX /as/ping")) == 2      # 7 and 8; 9 and 10 came after logging went off


# ---- Review Focus -------------------------------------------------------------------------------------------------

def test_messages_after_voice_ended_are_quiet(fresh):                  # RF1
    log_before = len(fresh.log())
    fresh.send("/as/string/new", 1, 92.0, 0.0, 0.3)
    fresh.send("/as/string/new", 2, 60.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.3)                        # 1 ends by itself (DetectSilence)
    fresh.send("/as/string/pluck", 2, 0.2, 0.3)
    pluck_and_ring(fresh, 0.2)
    fresh.send("/as/string/mute", 2, 0.035)                            # 2 ends by its release
    deadline = time.monotonic() + 20
    while fresh.stats()[2] > 0 and time.monotonic() < deadline:
        time.sleep(0.25)
    assert fresh.stats()[2] == 0
    m = fresh.mark()
    for i in (1, 2):
        fresh.send("/as/string/tune", i, 70.0)
        fresh.send("/as/string/pan", i, 0.5)
        fresh.send("/as/string/mute", i, 0.035)
    pluck_and_ring(fresh, 0.3)
    assert fresh.errors(m) == []
    assert "FAILURE" not in fresh.log()[log_before:]


def test_set_on_voice_whose_end_notice_is_late_is_quiet(fresh):       # RF1, the race: ended, n_end not yet in
    fresh.send("/as/string/new", 1, 60.0, 0.0, 0.3)
    fresh.send("/as/string/pluck", 1, 0.2, 0.8)
    pluck_and_ring(fresh, 0.2)
    log_before = len(fresh.log())
    fresh.send("/as/test/kill_voices")
    fresh.send("/as/string/tune", 1, 62.0)
    fresh.send("/as/string/pan", 1, 0.3)
    fresh.send("/as/string/mute", 1, 0.035)
    pluck_and_ring(fresh, 0.5)
    fresh.request("/as/ping", 1, reply="/as/pong")                       # let the server's error posts arrive
    time.sleep(1.0)
    assert "FAILURE" not in fresh.log()[log_before:]


def test_int_args_accepted_for_floats(fresh):                          # RF2
    m = fresh.mark()
    fresh.send("/as/string/new", 7, 62, 0, 0)
    fresh.send("/as/string/pluck", 7, 0, 1)
    fresh.send("/as/growl", 1, 0)
    fresh.send("/as/bend", -2)
    assert fresh.fx_until(lambda a: abs(a[2] + 2) <= 0.01)
    assert fresh.errors(m) == []


def test_preset_switch_no_pop(fresh, tmp_path):                        # RF5
    fresh.record(tmp_path / "switch.wav")
    for i, midi in enumerate((48.0, 55.0, 60.0), start=1):
        fresh.send("/as/string/new", i, midi, 0.0, 0.3)
        fresh.send("/as/string/pluck", i, 0.2, 0.8)
    fresh.send("/as/growl", 1.0, 0.5)                                 # the wobble is only heard through the growl
    fresh.send("/as/wobble", 1, 2)
    pluck_and_ring(fresh, 1.0)
    fresh.send("/as/preset", C)
    pluck_and_ring(fresh, 0.5)
    w = fresh.stop()
    t_switch = cliff(w, after=onset(w) + 0.2)                          # the switch mutes the voices: a cliff
    assert t_switch is not None
    # a pop is a burst above 6 kHz (retune_transient_db); scan around the switch
    scores = [v for v in retune_transient_db(w, list(t_switch + np.arange(-0.02, 0.1, 0.005))) if v is not None]
    assert scores and max(scores) <= 6
