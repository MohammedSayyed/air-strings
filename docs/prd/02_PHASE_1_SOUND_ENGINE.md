# Phase 1: Sound engine in SuperCollider (PRD + implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A headless SuperCollider engine that plays Air Strings' **electric** voice over OSC protocol v1 and sounds like the reference engine. That means steel strings each through their own amp, a cab, a growl/wobble stage locked to a beat clock, a whammy that bends every string, a small room, no clicks and low latency.
**Architecture:** brief §8 and [REF-D06](../refs/diagrams/REF-D06_sound_engine_flow.png).
- One synth per pluck (string → pickup → its own amp → gate → pan) writes to a stereo voice bus.
- One FX synth (cab → growl → room → limiter) reads it.
- A control bus carries the whammy bend to every voice.
- Every string owns at most one live voice.
**Tech stack:** SuperCollider 3.14.1 (DEC-24; was 3.13.0), sc3-plugins 3.13.0 (`DWGPlucked2`, `JPverb`), core `BEQSuite`, `DetectSilence`, `Limiter`, `RandID`/`RandSeed`; Python 3.11 + python-osc, soundfile, librosa, pyloudnorm, scipy for tests.
**Spec:**
- The brief (especially §5 B3–B10 and §8) and Appendix B (normative API).
- Appendix C.5 for the preset values.
- `reference/sc_spike/electric_reference.scd` and `render_jobs.scd`: the working reference engine, read-only.
- `reference/phrases/*.json` (the test phrases) and `reference/spike_analysis/electric_metrics.py` (the metrics).
- `reference/spike_analysis/calibration.json`: what the reference engine measured. [REF-A06](../refs/analysis/REF-A06_electric_B_calibration.png) plots it.
- The audio in `docs/refs/audio/`.

## Global constraints
- **`DWGPlucked2`'s `freq` input is control-rate.** Never pass it an audio-rate signal: in the spike that corrupted everything downstream (about a 65× blow-up after `LeakDC`). Tension modulation uses `EnvGen.kr`; the bend is `Lag.kr(In.kr(bendBus), 0.04).midiratio`.
- **One synth per pluck, created with its excitation.** The UGen frees itself when `gate` drops and frees an unexcited synth at once. An excited voice never ends by itself while gate = 1, so every voice carries `DetectSilence.ar(string, 1e-5, 0.25, doneAction: 2)` on the string signal (DEC-20).
- **The amp lives in the voice** for B and C (`perString: true`), so chords stay clean (DEC-03). A (`perString: false`) puts it on the bus and exists only for comparison.
- **The mute/choke gate sits after the amp:** `pick * EnvGen.ar(Env([1, 1, 0], [0, 1], -4, releaseNode: 1), gate, timeScale: release)` (DEC-18).
- **Picking dynamics:** `driveEff = drive * min(1, ((0.15 + 0.85·force) / (0.15 + 0.85·0.85))^2.5)` (DEC-16).
- **Whammy** = one control bus read by every voice, so a string plucked while the bar is down starts bent (DEC-15). **Wobble** = a beat clock in the FX synth: `beat = Phasor.kr(0, bpm/60 · ControlDur.ir, 0, 1)`; `div` is latched on each beat wrap; the LFO is `(1 − |2·frac(beat·div) − 1|)^1.5` (DEC-14).
- **Limiter:** ceiling 0.84 (−1.5 dBFS), **lookahead 0.002 s** (the output is delayed by 2 × lookahead = 4 ms; v1's 10 ms cost 20 ms) (DEC-19).
- **Port the reference values unchanged** (Appendix C.5): masters B 0.39, A 0.22, C 0.34 give −18 LUFS on the audition phrase; growl makeup 1.78 (+5 dB, DEC-17).
- Engine constants:
  - releases and lags: `MUTE_RELEASE` 0.035 s, `CHOKE_RELEASE` 0.008 s, `RETUNE_GLIDE` 0.025 s, `BEND_LAG` 0.04 s;
  - `VOICE_CAP` 48; `TEMPO_BPM` 150 (clamp 60–200); `FX_REPLY_HZ` 60;
  - server at 48 kHz, hardware buffer 256, block 64, memSize 65536 KB, numRGens 64.
- **Deterministic tests:** the voice SynthDef has ir controls `seed` (default −1) and `rid` (default 0), and starts with `RandID.ir(rid); RandSeed.ir(seed >= 0, seed.max(0))`.
  - Renders pass `seed = base + 1000·id + n` (n = that string's pluck count) and `rid = id % 64`. Humanising is seeded the same way, with `thisThread.randSeed = base + 1000·id + n` before drawing.
  - A strum and its solo notes therefore get identical excitation, which the chord-clarity test needs. Live play passes seed −1.
- Humanise (live): force × (1 ± 0.06), pos ± 0.02 (`rand2`), no pitch jitter (as auditioned).
- **Pitch metric:** pYIN, `resolution=0.02`, `frame_length=4096` (2048 for the whammy track), on **dry** renders. The reference measured +0.3 cents on every probe note.
- The default preset is one value, `~asDefaultPreset = \electric_B_per_string` in `sc/engine/config.scd` (DEC-03).

## Review focus (this phase)
1. A voice that freed itself, via `DetectSilence` or its own release, then gets a tune or mute → no `FAILURE /n_set Node not found` spam. The voice manager must clear `node` when the synth ends (`/n_end` or `onFree`).
2. A burst of 100+ plucks in a second (a fast strum on a big web) → no CPU spike past the cap; the oldest voices are stolen with a choke, not a click.
3. A preset switch while strings ring and the wobble runs → no pop. Voices mute (35 ms), the old FX fades out (50 ms) while the new one fades in, and the expression state (depth, w, wobble, tempo, bend) carries over.
4. NaN, Inf or out-of-range args from a TD bug → clamped (ranges in Appendix B) or rejected with `/as/error`, never passed to the server. The bend clamps to −12 … +2 and the tempo to 60–200.
5. The engine restarts while TD runs → `/as/ready` is sent again, and TD's resync rebuilds the strings **and** the expression state (TD side in Phase 3).

---

## 1. Requirements
| ID | Requirement |
|---|---|
| P1-R01 | `sc/engine/main.scd` boots the server with the options above, allocates the voice bus (`Bus.audio(s, 2)`) and the bend bus (`Bus.control(s, 1)`, value 0), and builds the SynthDefs for all three presets. It starts the default preset's FX synth at the tail of an FX group after the voices group, opens the OSC API on 57120, and prints `AS_ENGINE_READY`. It then sends `/as/ready 1 <preset> 48000` to 127.0.0.1:7401, and answers `/as/hello` with `/as/ready` at any time. |
| P1-R02 | Implements Appendix B exactly: every address, argument, clamp range and error. |
| P1-R03 | Voice = `\as_voice_<preset>` and FX = `\as_fx_<preset>_<variant>`, built by the same builders as `reference/sc_spike/electric_reference.scd`. Live uses variant `full`; tests also use `dry` (no room), `raw` (no room, no limiter), `nolim` (room, no limiter) and `debug` (full + `[w_eff, beat]` on output channels 2–3). |
| P1-R04 | A pluck chokes the string's live voice (8 ms), then starts a new voice with the string's current midi and pan, `bendBus` = the bend bus, and humanised force/pos. |
| P1-R05 | A mute sets gate 0 with `release` (default 35 ms); a tune sets `freq` on the live voice (`Lag.kr` 25 ms) and stores midi for future plucks; a pan sets the live voice and future plucks; a free mutes (8 ms) and forgets. |
| P1-R06 | **Expression:** `/as/bend st` sets the bend bus (clamped); `/as/growl depth w` sets the FX `depth` and `w`; `/as/wobble on div` sets `lfoOn` and `div`; `/as/tempo bpm` sets `bpm`. All of them persist across preset switches and are reported in `/as/fx_state`. |
| P1-R07 | **FX state reply:** the FX synth runs `SendReply.kr(Impulse.kr(replyRate), '/as_fx', [w_eff, depth_lagged, bend, beat])`; sclang forwards each reply to TD as `/as/fx_state f f f f`. The rate is 60 Hz while `fx_reply` = 1 (the default), and 0 disables it. |
| P1-R08 | Voice cap 48: when exceeded, choke the oldest live voice (8 ms). Voices also end on their own via `DetectSilence`; the voice manager clears the node reference on `/n_end`. |
| P1-R09 | `/as/stats?` replies with avgCPU, peakCPU, live voices and strings. `/as/ping` replies `/as/pong`. |
| P1-R10 | Test-only API, enabled when env `AS_TEST=1`: `/as/test/record s path` starts recording the main output, `/as/test/stop` stops it, and `/as/test/seed i n` seeds the RNG. |
| P1-R11 | **Quality (automated, NRT):** see the Gate G1 metrics. Every metric must land within its threshold. The reference engine's own numbers are in `calibration.json`. |
| P1-R12 | **CPU:** 24 ringing voices + FX at avgCPU < 35 %, and 48 voices (the cap) < 50 %, on the M1 Pro. The reference engine measured 12.7 % and 18 % on a 2.3 GHz Xeon core. |
| P1-R13 | **Voice lifetime:** after the last pluck, `/as/stats?` reports 0 voices within 20 s. The reference engine measured 3.8 s for A♭6 to 12 s for E♭2, with all voices gone by about 14 s. |
| P1-R14 | **Listening sign-off:** the live engine playing the audition phrase in B sounds like `docs/refs/audio/reference_engine_electric_B.wav` (COBRA). COBRA also confirms the +5 dB growl makeup (DEC-17) against `audition_electric_B_amp_per_string.wav`, the version he picked. |

## 2. Files and interfaces
| File | Contents / interface |
|---|---|
| `sc/engine/config.scd` | `~asProtocolVersion = 1`, ports, server options, the engine constants above, `~asDefaultPreset = \electric_B_per_string` |
| `sc/engine/presets.scd` | `~asCommon` (shared constants: `exc`, `str`, `pickup`, `amp`, `dyn`, `cab`, `growl`, `room`, `voiceOut`, `sub`, `silence`, `limit`, `limitLook`) and `~asPresets` (B, A, C: `perString, drive, sub, comb, formantGain, roomMix, master`), ported from the reference. |
| `sc/engine/synthdefs.scd` | `~asAmp.(sig, drive)`, `~asCab.(sig)`, `~asBuildVoiceDef.(name) -> SynthDef` (args `out, freq, pan, force, pos, gate, release, glide, bendBus`; ir controls `seed`, `rid`), `~asBuildFxDef.(name, variant) -> SynthDef` (args `in, out, gate, depth, w, lfoOn, div, bpm, lfoDepth, master, roomMix, bendBus, replyRate, dbgOut`; `gate` drives a 50 ms fade-in/fade-out with doneAction 2). |
| `sc/engine/voices.scd` | `~asNew.(id, midi, pan)`, `~asTune.(id, midi)`, `~asPan.(id, pan)`, `~asPluck.(id, pos, force)`, `~asMute.(id, release)`, `~asFree.(id)`, `~asAllMute.()`, `~asAllFree.()`, `~asSetPreset.(name)`, `~asBend.(st)`, `~asGrowl.(depth, w)`, `~asWobble.(on, div)`, `~asTempo.(bpm)`, `~asParam.(key, value)`, `~asStats.() -> [avg, peak, voices, strings]` |
| `sc/engine/osc_api.scd` | OSCdefs for Appendix B (+ the test API when `AS_TEST=1`); validation → `/as/error`; the `/as_fx` reply → `/as/fx_state` forwarder |
| `sc/engine/main.scd` | boot + load the above + ready handshake |
| `sc/tests/render_phrase.scd` | argv: `preset variant phrasePath outPath [seed]`; loads `presets.scd` and `synthdefs.scd` (**the same builders as live**) and renders NRT at 48 kHz with the semantics of `reference/sc_spike/render_jobs.scd` (ops `new, tune, pan, pluck, mute, free, bend, growl, wobble, tempo`). The `debug` variant records 4 channels. |
| `tests/fixtures/phrases/*.json` | copied unchanged from `reference/phrases/`: `audition, probe, mute, retune, dynamics, strum, strum_solo_0…4, whammy, growl, growl_off, wobble, cpu24, cpu48` |
| `tools/audio_metrics.py` | `loudness_lufs, true_peak_dbtp, pitch_track, pitch_cents_error, level_db, segment_lufs, difference_db, mute_drop_db, chug_gaps_db, retune_transient_db, onset_ms, superposition_error_db, growl_response_centroid, limiter_gr_db, beat_wraps, wobble_rates, lfo_minima, max_block_step, max_w_at_beats`. `reference/spike_analysis/electric_metrics.py` implements each one, some inline; port them as named functions. |
| `tests/sc/phrase_helpers.py` | `tune_ops(name) -> list[tuple[float, float]]` (the phrase's tune times and notes) and `lagged_bend(name, t, lag) -> np.ndarray` (the phrase's bend ops, held between ops and passed through a one-pole lag whose 60 dB time is `lag`) |
| `tools/osc_phrase.py` | `play(phrase_json, host, port, preset=None)` sends a phrase to a live engine with the same timings (expression ops included) |

Notes:
- `String.parseJSON` in sclang 3.13 may hand numbers back as Strings, so always convert with `.asFloat` and `.asInteger` (the reference renderer does).
- Bus layout in NRT: voices in group 1 at the head, the FX in group 2 after it, the voice bus at 16 and the bend bus at control 100 (as in the reference).

## 3. Tasks

### Task 1.1: Presets, SynthDefs, NRT renderer and tone metrics
**Files:** create `sc/engine/config.scd`, `presets.scd`, `synthdefs.scd`, `sc/tests/render_phrase.scd`, `tests/fixtures/phrases/*.json` (copy), `tools/audio_metrics.py`; test `tests/sc/test_render_metrics.py`.
**Interfaces:**
- Consumes: `tools.sc_paths.run_sclang` (Phase 0).
- Produces: a pytest fixture `render(preset, variant, phrase, seed=20261209) -> Path` (cached per session under `out/renders/`); the metric functions above.

- [ ] **Step 1: Write the failing tests.**
```python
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
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/sc/test_render_metrics.py -q`. Expected: FAIL (no renderer).
- [ ] **Step 3:** Port the reference.
  - The constants go into `presets.scd`. The voice and FX builders go into `synthdefs.scd`, keeping the control-rate freq, the amp in the voice, the gate after the amp, `DetectSilence` and the 2 ms limiter.
  - `render_phrase.scd` turns the phrase JSON into a Score with the pluck/choke/mute/tune semantics of P1-R04/R05 and the seeding rule above.
- [ ] **Step 4:** Run the tests. Expected: all pass, and each number within a few percent of `calibration.json`. If one misses, compare your SynthDef with the reference line by line before touching any value. If a value must change, change **only** `master` (loudness) and note it in the gate report.
- [ ] **Step 5:** Commit: `feat(sc): electric presets, synthdefs, NRT renderer + tone metric tests`.

### Task 1.2: Expression in NRT: whammy, growl, wobble
**Files:** extend `synthdefs.scd` (FX `debug` variant, beat clock, growl makeup) and `render_phrase.scd` (ops `bend, growl, wobble, tempo`); test `tests/sc/test_expression_metrics.py`.
**Interfaces:**
- Consumes: Task 1.1's builders and `render` fixture.
- Produces: the FX controls `depth, w, lfoOn, div, bpm, bendBus` and the debug channels `[w_eff, beat]`, which Task 1.3 drives live.

- [ ] **Step 1: Write the failing tests.**
```python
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
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/sc/test_expression_metrics.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement the beat clock, the `div` latch, the 30 ms crossfade between manual w and the LFO (`onL = Lag.kr(lfoOn, 0.03)`), the growl makeup, and the bend bus in the voice, all as in the reference.
- [ ] **Step 4:** Run. Expected: all pass.
- [ ] **Step 5:** Commit: `feat(sc): whammy bus, growl, beat-locked wobble + expression metric tests`.

### Task 1.3: Voice manager, OSC API and live engine
**Files:** create `sc/engine/voices.scd`, `osc_api.scd`, `main.scd`, `tools/osc_phrase.py`; tests `tests/sc/conftest.py` and `tests/sc/test_osc_api.py`. The `engine` fixture in `conftest.py` starts `sclang sc/engine/main.scd` with `AS_TEST=1` and waits for `AS_ENGINE_READY` (30 s timeout). It yields an OSC client plus a reply server on 7401, and always kills sclang.
**Interfaces:**
- Consumes: the builders from Tasks 1.1–1.2.
- Produces: the live engine on 57120 implementing Appendix B; `tools.osc_phrase.play(...)`.

- [ ] **Step 1: Write the failing tests:**
  - `test_hello_gets_ready`: `/as/hello 1` → `/as/ready` with proto 1, `electric_B_per_string` and 48000, within 1 s.
  - `test_pluck_produces_sound`: record → new + pluck → stop; peak > −30 dBFS.
  - `test_new_is_silent`: new only → recording peak < −80 dBFS.
  - `test_tune_retunes_ringing_voice`: pluck midi 60, tune 63 at +0.4 s; pYIN before ≈ 60 and after ≈ 63, ±10 c; no second onset.
  - `test_mute_silences`: the level 60 ms after the mute is ≥ 40 dB below the level before it (`/as/param room_mix 0` first).
  - `test_repluck_chokes_previous`: two plucks 0.3 s apart on one id → live voices == 1 via `/as/stats?`.
  - `test_unknown_string_id_reports_error`: pluck id 999 → `/as/error` contains "999".
  - `test_nan_args_rejected`: a pluck with NaN force → `/as/error`; the engine still answers ping.
  - `test_param_unknown_key_errors`: `/as/param body_wet 1` → `/as/error` (`body_wet` is gone in rev 2).
  - `test_preset_switch`: `/as/preset electric_C_brostep` then `/as/hello` → ready reports C.
  - `test_preset_switch_keeps_expression`: set growl 1 0.4, wobble 1 2, tempo 120, then switch preset → `/as/fx_state` still shows depth ≈ 1, an LFO period of 0.25 s, and the same bend.
  - `test_bend_bends_all_ringing_voices`: strings 60 and 67 ringing; `/as/bend -2` → both measured −200 c ± 10 c after 100 ms; a new pluck at 72 measures 70.
  - `test_bend_and_tempo_clamp`: `/as/bend -30` measures −1200 c; `/as/tempo 500` → beat wraps every 0.3 s (200 BPM) in `fx_state`.
  - `test_fx_state_streams_at_60hz`: 55–65 `/as/fx_state` messages per second; `/as/param fx_reply 0` stops them.
  - `test_growl_and_wobble_reach_fx`: `/as/growl 1 0.3` → within 100 ms, `fx_state` depth ≥ 0.95 and w_eff 0.3 ± 0.02; `/as/wobble 1 2` → w_eff minima 0.2 s apart, each on a beat wrap ± 1 control block.
  - `test_voice_cap_steals`: 60 plucks on 60 strings within 0.5 s → stats voices ≤ 48; no server FAILURE lines in the sclang log.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
  - Clear the string's `node` when the synth ends (NodeWatcher / `onFree`), because voices now also free themselves.
  - Swap presets as follows: mute all voices (35 ms), set the old FX `gate` 0 (50 ms fade, doneAction 2), and start the new FX with the current `depth, w, lfoOn, div, bpm`.
- [ ] **Step 4:** Run `.venv/bin/pytest tests/sc -q`. Expected: all pass. Then grep the sclang log for `FAILURE`. Expected: none.
- [ ] **Step 5:** Commit: `feat(sc): live engine, voice manager, OSC API v1 with expression`.

### Task 1.4: CPU, robustness and voice lifetime
**Files:** test `tests/sc/test_engine_load.py`.
- [ ] **Step 1: Write the failing tests:**
  - `test_24_voices_under_35pct_cpu`: 24 strings across the range, all plucked in 0.5 s, then `/as/stats?` after 1 s → avgCPU < 35.
  - `test_48_voices_under_50pct_cpu`: the same with 48 voices → avgCPU < 50.
  - `test_flood_500_msgs_no_crash`: 500 mixed messages (including bend, growl and wobble) in 1 s → ping still answers within 50 ms.
  - `test_voices_free_after_decay` (mark `slow`): pluck the six probe notes → `/as/stats?` voices == 0 within 20 s.
- [ ] **Step 2:** Run. Expected: FAIL or pass. If CPU fails, first check the server's hardware buffer, then the JPverb `size`; never move the amp out of the voice.
- [ ] **Step 3:** Fix until green.
- [ ] **Step 4:** Commit: `test(sc): load, robustness and voice lifetime`.

### Task 1.5: Listening sign-off and Gate G1
- [ ] Start the engine. Run `.venv/bin/python tools/osc_phrase.py tests/fixtures/phrases/audition.json --preset electric_B_per_string` and record it with `/as/test/record` to `docs/gates/G1/live_electric_B.wav`.
- [ ] COBRA compares it with `docs/refs/audio/reference_engine_electric_B.wav` (target) and `audition_electric_B_amp_per_string.wav` (the version he picked). He signs off or asks for changes (record those as new preset values plus a re-run of 1.1–1.2), and confirms or rejects the growl makeup (DEC-17).
- [ ] Write `docs/gates/G1/GATE_REPORT.md`.

## 4. Gate G1
| Check | Command / method | Pass |
|---|---|---|
| Tone metrics (NRT) | `.venv/bin/pytest tests/sc/test_render_metrics.py -q` | all pass, all presets where marked |
| Expression metrics (NRT) | `.venv/bin/pytest tests/sc/test_expression_metrics.py -q` | all pass |
| Live API | `.venv/bin/pytest tests/sc/test_osc_api.py -q` | all pass; 0 `FAILURE` lines in the log |
| Load + lifetime | `.venv/bin/pytest tests/sc/test_engine_load.py -q` (incl. `slow`) | avgCPU < 35 % (24) and < 50 % (48); flood survives; voices back to 0 within 20 s |
| Latency (engine) | `/as/ping` RTT with the engine running; onset test | RTT < 5 ms average; onset ≤ 10 ms (incl. the 4 ms limiter) |
| Live timing (DEC-23, added 2026-12-09) | `.venv/bin/pytest tests/sc/test_live_timing.py -q`: `mute.json` played live in stamped bundles and recorded from its t = 0. Run on a **quiet machine**: one TouchDesigner, the repo's `out/` excluded from Spotlight, nothing heavy in the background (COBRA, 2026-12-09) | 5 runs in a row pass. In each run, every pluck onset is within ± 15 ms of its phrase time and every chug gap is ≥ 30 dB on the full output (offline render 35–36 dB) |
| Listening | `live_electric_B.wav` vs the reference and audition WAVs | COBRA: "same instrument"; DEC-17 confirmed or changed |
| Evidence | `docs/gates/G1/`: pytest logs, live WAV, stats output, a metrics table next to `calibration.json` | committed |

## 5. References
- Audio:
  - `docs/refs/audio/reference_engine_electric_B.wav`: the reference engine on `audition.json`, −18 LUFS. **This is the target.**
  - `audition_electric_B_amp_per_string.wav`, `audition_electric_A_one_amp.wav`, `audition_electric_C_brostep_growl.wav`: the audition as COBRA heard it, −14 LUFS. These have the growl 5 LU lower and looser mutes.
  - Spectrograms: [REF-A05](../refs/analysis/REF-A05_electric_audition_spectrograms.png).
- Calibration: [REF-A06](../refs/analysis/REF-A06_electric_B_calibration.png), `reference/spike_analysis/calibration.json`.
- Signal flow: [REF-D06](../refs/diagrams/REF-D06_sound_engine_flow.png). OSC: [REF-D04](../refs/diagrams/REF-D04_osc_sequence.png).

## 6. Risks
| Risk | Mitigation |
|---|---|
| `DWGPlucked2` behaves differently on macOS arm64 | The NRT metrics run on the Mac; the doctor already proves it loads. Fallback: a `Pluck`-based string ×2 + position comb on the excitation (`\as_voice_core_<preset>`), only if G1 fails and COBRA agrees. |
| The amp per voice costs more CPU on the Mac than measured | 24 voices measured 12.7 % on a 2.3 GHz Xeon; the M1 Pro core is faster. If it's still tight, lower `VOICE_CAP` before touching the sound. |
| Growl on a big chord grits (the growl's `tanh` sits on the shared bus) | Intentional: the growl is a bass/lead effect, and the plain guitar path stays per string. If COBRA dislikes it on chords, the fix is a cleaner growl saturation, not moving the amp. |
| Live latency higher than expected | Hardware buffer 256 → 128 if the device allows; measure in Phase 5. The limiter adds 4 ms, by design. |
| Loudness drifts with random excitation | Tests allow ±1.5 LU (unseeded renders measured −18.3 … −18.7); seeded NRT is deterministic. |
| The output device doesn't support 48 kHz (some Bluetooth headphones), so boot fails | Retry boot with `sampleRate = nil` (use the device rate) and report the real rate in `/as/ready`. NRT tests stay at 48 kHz. Prefer wired headphones or the built-in output for playing (Bluetooth adds 100+ ms). |

## 7. Definition of done
Gate G1 is green, COBRA has signed off on the voice and on DEC-17, and the gate report lists your measured numbers next to `calibration.json`.

## 8. Notes from the spikes (read before coding)
- **Run the reference first.** `reference/spike_analysis/run_jobs.py` renders any phrase with `reference/sc_spike/render_jobs.scd`, and `electric_metrics.py` measures it. Your engine should land near the same numbers. With the same seed, the pack's reference renders the probe phrase bit-identically twice.
- Variants proved where problems came from: `dry` (no room) for mute, pitch and growl tests; `raw` (no room, no limiter) for superposition; `nolim` for limiter headroom; `debug` for the wobble.
- **Measured, not guessed:** the high-gain mute (8 dB in 60 ms before the post-amp gate), the dead dynamics (0.7 dB between force 0.1 and 0.95 before force drove the amp), the growl level dip (−5 LU before makeup), the limiter delay (20 ms at a 10 ms lookahead), and voices that never ended (48 still alive after 40 s). Each fix is in the reference and has a test above.
- The growl's "brightness" can't be measured with a plain spectral centroid on a low note: F1 grabs the strong low harmonics. Measure the growl's response relative to the same render with the growl off (`growl_off.json`, same seed), as `growl_response_centroid` does.
- JPverb wet output ≈ input level, so the room mix maps directly to D/R. B's room is 0.10, so a mute on the `full` variant leaves about a 25–35 dB tail by design. That's why the mute tests run on `dry`.
- The acoustic spike (v1 pack) is in `reference/legacy_acoustic/` if the acoustic presets ever come back (DEC-12).
