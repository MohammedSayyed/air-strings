# Phase 1 Sound Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A headless SuperCollider engine that plays the electric voice over OSC protocol v1 (Appendix B) and measures like the reference engine (`calibration.json`).

**Architecture:** One synth per pluck (string → pickup → its own amp → gate → pan) writes to a stereo voice bus. One FX synth (cab → growl → room → limiter) reads it. A control bus carries the whammy bend to every voice. The NRT renderer and the live engine load **the same** `config.scd`, `presets.scd` and `synthdefs.scd`. Python tests measure NRT renders and drive the live engine over OSC.

**Tech Stack:** SuperCollider 3.13.0 + sc3-plugins 3.13.0 (`DWGPlucked2`, `JPverb`); Python 3.11 venv: pytest, numpy, python-osc, soundfile, librosa, pyloudnorm, scipy.

**Spec:** `docs/prd/02_PHASE_1_SOUND_ENGINE.md` (the PRD). Its task list and its test code are normative: **copy the PRD's test blocks verbatim** (§3 Task 1.1 lines 95–169, Task 1.2 lines 184–226) and its named live tests (Tasks 1.3–1.4). This plan adds only what the PRD leaves open. Also read the brief §8, Appendix B (normative API), Appendix C.5 (values), and the reference `reference/sc_spike/electric_reference.scd`, `render_jobs.scd`, `reference/spike_analysis/electric_metrics.py`.

## Global Constraints
- Work on branch `phase-1-sound-engine` (from the signed-off `phase-0-foundation`). One commit per task, message as in the PRD, ending with the `Co-Authored-By` line.
- Tests first: write the failing test, watch it fail, implement, watch it pass, commit.
- `DWGPlucked2`'s `freq` is control-rate only. One synth per pluck. `DetectSilence.ar(string, 1e-5, 0.25, doneAction: 2)` on every voice (DEC-20). Amp in the voice for B and C (DEC-03). Gate after the amp (DEC-18). Limiter lookahead 0.002 s (DEC-19). Whammy = one control bus; wobble LFO on the FX synth's beat clock (DEC-14/15).
- **Port, don't import.** Copy the reference builders into `sc/engine/`; never `load` a file from `reference/`. Reference values go in unchanged (Appendix C.5). If a metric misses, diff against the reference line by line; the only value you may change is a preset's `master`, and that goes in the gate report.
- No magic numbers in SC code: constants live in `sc/engine/config.scd` (engine-wide) or `presets.scd` (sound), named as in Appendix C.5.
- `String.parseJSON` may return numbers as Strings: always `.asFloat` / `.asInteger`.
- Protocol: `~asProtocolVersion = 1`. Appendix B is not changed in this phase. The test-only messages below are not part of Appendix B (P1-R10).
- Evidence goes in `docs/gates/G1/`.

## Review Focus
1. **A voice ended on its own (`DetectSilence` or release), then gets a `tune`, `mute` or `pan`.** Expect no `FAILURE /n_set Node not found` and no `/as/error`: the string just has no ringing voice. Test: `test_messages_after_voice_ended_are_quiet` (Task 3).
2. **TD sends ints where Appendix B says float** (python-osc and TD both send `0` as `i`). `/as/bend -2`, `/as/string/new 7 62 0 0` and `/as/growl 1 0` must work like their float forms. Test: `test_int_args_accepted_for_floats` (Task 3).
3. **TD is open while pytest runs**, so 7401 is taken by TD's `io/osc_in`. The engine must send replies to the port in env `AS_REPLY_PORT` (default 7401), and the test fixture must use a free port, as `tests/conftest.py` already does for the echo. Port 57120 taken by another sclang → the engine prints `AS_ENGINE_WRONG_PORT <port>` and exits 1, like `echo.scd`. Test: `test_engine_refuses_wrong_port` (Task 3).
4. **The test run kills sclang and leaves scsynth running**, so the next boot fails with "address in use". The fixture's teardown sends `/as/test/quit` (quits the server, then `0.exit`), waits up to 5 s, and kills only as a last resort. Test: `test_engine_boots_twice` (Task 3).
5. **A preset switch while strings ring and the wobble runs pops** (PRD review focus 3). Test: `test_preset_switch_no_pop` (Task 3).

---

## File map
| File | Responsibility |
|---|---|
| `sc/engine/config.scd` | `~asProtocolVersion`, ports, server options, engine constants (C.5 engine-wide), humanise and clip ranges, NRT bus numbers, `~asDefaultPreset` |
| `sc/engine/presets.scd` | `~asCommon`, `~asPresets` (C.5) |
| `sc/engine/synthdefs.scd` | `~asAmp`, `~asCab`, `~asBuildVoiceDef`, `~asBuildFxDef` |
| `sc/tests/render_phrase.scd` | NRT: phrase JSON → Score → WAV |
| `sc/engine/voices.scd` | voice manager + expression state (PRD §2 function list) |
| `sc/engine/osc_api.scd` | OSCdefs, validation, replies, test API |
| `sc/engine/main.scd` | boot, load, handshake |
| `tools/audio_metrics.py` | metric functions (PRD §2 list) |
| `tools/osc_phrase.py` | play a phrase at a live engine |
| `tools/g1_metrics.py` | measured-vs-`calibration.json` table for the gate report |
| `tests/sc/conftest.py` | `render` fixture (session), `engine` fixture (module) + per-test reset |
| `tests/sc/phrase_helpers.py` | `tune_ops`, `lagged_bend` |
| `tests/sc/test_render_metrics.py`, `test_expression_metrics.py`, `test_osc_api.py`, `test_engine_load.py` | the PRD's tests + the Review Focus tests |
| `tests/fixtures/phrases/*.json` | copied unchanged from `reference/phrases/` |

---

### Task 1: Presets, SynthDefs, NRT renderer and tone metrics (PRD Task 1.1)

**Files:**
- Create: `sc/engine/config.scd`, `sc/engine/presets.scd`, `sc/engine/synthdefs.scd`, `sc/tests/render_phrase.scd`, `tools/audio_metrics.py`, `tests/sc/__init__.py`, `tests/sc/conftest.py`, `tests/sc/phrase_helpers.py`, `tests/fixtures/phrases/*.json` (copy all 17 from `reference/phrases/`)
- Modify: `pyproject.toml` (register the `slow` marker)
- Test: `tests/sc/test_render_metrics.py`

**Interfaces:**
- Consumes: `tools.sc_paths.run_sclang(script, *args, timeout=120) -> CompletedProcess`.
- Produces:
  - Fixture `render(preset: str, variant: str, phrase: str, seed: int = 20261209) -> np.ndarray` (float, shape `(n, channels)`, 48 kHz). The PRD says `-> Path`, but its tests index the result as audio, so it returns the array. Cached at `out/renders/<preset>_<variant>_<phrase>_<seed>_<hash>.wav`, where `<hash>` = the first 10 hex chars of sha1 over `config.scd + presets.scd + synthdefs.scd + render_phrase.scd`. A changed engine re-renders; an unchanged one reuses the WAV across sessions.
  - `tests.sc.phrase_helpers.tune_ops(name) -> list[tuple[float, float]]`, `lagged_bend(name, t: np.ndarray, lag: float) -> np.ndarray` (port the step-hold + one-pole lag from `electric_metrics.py` lines 150–157: ops at `t + 0.001`, τ = lag / 6.91).
  - `tools/audio_metrics.py`, all taking audio arrays at 48 kHz (`SR = 48000`). Port each from `electric_metrics.py` unchanged; the ones it implements inline become:
    - `segment_lufs(x, t0, t1) -> float`: pyloudnorm block 0.4 s, or 0.2 s when the segment is shorter than 0.4 s (the reference used 0.4 for notes and 0.2 for the 0.24 s growl steps).
    - `chug_gaps_db(x, times) -> list[float]`: peak in `[t, t+0.1]` minus the minimum in `[t+0.17, t+0.199]`.
    - `difference_db(a, b, t0, t1) -> float`: the reference's `B_growl_off_identical_db`.
    - `limiter_gr_db(full, nolim, delay) -> np.ndarray`: the reference's 50 ms-block gain reduction, active blocks only (> −50 dBFS).
    - `onset_ms(x, t0) -> float`: as the reference's inline `onset_ms`.
    - Task 2's wobble functions are listed there.
- `sc/tests/render_phrase.scd` argv: `preset variant phrasePath outPath [seed]` (seed default −1). Prints `RENDER_DONE <outPath>`, then `0.exit`; on any error prints `RENDER_FAILED <reason>` and `1.exit`.
- SC builders: `~asBuildVoiceDef.(name)` with args `out, freq, pan, force, pos, gate, release, glide, bendBus` and ir `seed, rid`. `~asBuildFxDef.(name, variant)` with args `in, out, gate, depth, w, lfoOn, div, bpm, lfoDepth, master, roomMix, bendBus, replyRate, levelRate, dbgOut`.

- [ ] **Step 1: Copy the phrases and write the failing tests.** Copy `reference/phrases/*.json` to `tests/fixtures/phrases/` unchanged. `tests/sc/test_render_metrics.py` = the PRD's Task 1.1 test block verbatim, plus the imports it needs (`numpy as np`, `pytest`, the metric functions, `tune_ops`).
- [ ] **Step 2: Run it.** `.venv/bin/pytest tests/sc/test_render_metrics.py -q`. Expected: errors (fixture `render` not found / modules missing).
- [ ] **Step 3: `config.scd`.** Values from Appendix C.5 "engine-wide" and the PRD constraints:
  - `~asProtocolVersion = 1`, `~asLangPort = 57120`, `~asReplyPort = 7401`, `~asDefaultPreset = \electric_B_per_string`;
  - `~asMuteRelease = 0.035`, `~asChokeRelease = 0.008`, `~asRetuneGlide = 0.025`, `~asBendLag = 0.04`;
  - `~asBendRange = [-12, 2]`, `~asTempoRange = [60, 200]`, `~asTempoBpm = 150`, `~asFxReplyHz = 60`, `~asLevelReplyHz = 30` (Appendix B "about 30 Hz"), `~asVoiceCap = 48`, `~asFxFade = 0.05`;
  - server: 48000 Hz, hardware buffer 256, block 64, memSize 65536, numRGens 64, 2 outputs;
  - humanise ±0.06 force, ±0.02 pos; clips: force 0.05–1, pos 0.02–0.98;
  - NRT layout: `~asNrtVoiceBus = 16`, `~asNrtBendBus = 100`, `~asTestSeedBase = 20261209`.
- [ ] **Step 4: `presets.scd`.** Port `~asCommon` and `~asPresets` from the reference unchanged, minus `bendBus`, `voiceBus` and `str.bendLag`, which now live in `config.scd`.
- [ ] **Step 5: `synthdefs.scd`.** Port `~asAmp`, `~asCab` and both builders line for line. Voice defaults come from config: `release = ~asMuteRelease`, `glide = ~asRetuneGlide`, bend lag `~asBendLag`. Leave the FX additions (`gate`, `bendBus`, replies) to Task 2 so this task's renders match the reference exactly.
- [ ] **Step 6: `render_phrase.scd`.** Loads `config.scd`, `presets.scd` and `synthdefs.scd` from `sc/engine/`, then renders one phrase with the reference `render_jobs.scd` semantics (a group layout, events at `t + 0.001`, the seeding rule, choke on re-pluck, `debug` = 4 channels). Constants come from `config.scd`.
- [ ] **Step 7: `tools/audio_metrics.py`, `phrase_helpers.py`, `conftest.py` (`render`), and `slow` in `pyproject.toml`** (`markers = ["slow: takes longer than 10 s"]`). `render` raises with the last 30 lines of sclang output when `RENDER_DONE` is missing.
- [ ] **Step 8: Run.** `.venv/bin/pytest tests/sc/test_render_metrics.py -q`. Expected: all pass. Spot-check against `calibration.json`, e.g. B audition −17.99 LUFS, B superposition about −139 dB, A about +2.1 dB. If anything misses, diff the SynthDefs against the reference before touching any value.
- [ ] **Step 9: Commit.** `feat(sc): electric presets, synthdefs, NRT renderer + tone metric tests`

### Task 2: Expression in NRT: whammy, growl, wobble (PRD Task 1.2)

**Files:**
- Modify: `sc/engine/synthdefs.scd` (FX `gate`, `bendBus`, replies), `sc/tests/render_phrase.scd` (pass `bendBus` to the FX), `tools/audio_metrics.py`
- Test: `tests/sc/test_expression_metrics.py`

**Interfaces:**
- Consumes: Task 1's `render`, `pitch_track`, `pitch_cents_error`, `segment_lufs`, `difference_db`, `lagged_bend`.
- Produces:
  - FX SynthDef additions that Task 3 drives live:
    - `gate` (default 1): `EnvGen.kr(Env.asr(~asFxFade, 1, ~asFxFade), gate, doneAction: 2)` multiplies the output.
    - `bendBus`: the FX reads the bend for the reply.
    - `replyRate` (default 0): `SendReply.kr(Impulse.kr(replyRate) * (replyRate > 0), '/as_fx', [ww, dep, In.kr(bendBus), beat])`.
    - `levelRate` (default 0): `SendReply.kr(Impulse.kr(levelRate) * (levelRate > 0), '/as_level', RunningSum.rms(x, n))` for both channels, where `n = (48000 / ~asLevelReplyHz).asInteger` is computed in sclang when the def is built.
  - Metric functions (each a port of `electric_metrics.py` lines 182–208; debug channels 2 = `w_eff`, 3 = `beat`, sampled every 64 samples):
    - `beat_wraps(x) -> np.ndarray`: times where the beat drops by more than 0.5.
    - `wobble_rates(x) -> dict[str, float]` in Hz, keys exactly `"1/4@150", "1/8@150", "1/8T@150", "1/16@150", "1/16@120"`, with the reference's segment bounds.
    - `lfo_minima(x, after, spacing) -> list[float]`: local minima of `w_eff` below 0.02 after `after`. Keep only those followed by the next minimum at `spacing` ± 10 %, so the first entry is where the new rate starts.
    - `max_block_step(x, t0, t1) -> float` and `max_w_at_beats(x, t0, t1) -> float`.
    - `growl_response_centroid(on, off, t0, t1) -> float`.

- [ ] **Step 1: Write the failing tests.** `tests/sc/test_expression_metrics.py` = the PRD's Task 1.2 block verbatim, plus imports (`spearmanr` from `scipy.stats`).
- [ ] **Step 2: Run.** `.venv/bin/pytest tests/sc/test_expression_metrics.py -q`. Expected: FAIL (missing metric functions). Note which ones pass already: the beat clock, growl makeup and bend bus are already in the ported reference.
- [ ] **Step 3: Implement** the metric functions and the FX additions above. The 50 ms fade-in leaves renders unchanged from 0.05 s on, and every phrase's first pluck is at ≥ 0.2 s.
- [ ] **Step 4: Run both NRT files.** `.venv/bin/pytest tests/sc/test_render_metrics.py tests/sc/test_expression_metrics.py -q`. Expected: all pass (the renders are new because the hash changed).
- [ ] **Step 5: Commit.** `feat(sc): whammy bus, growl, beat-locked wobble + expression metric tests`

### Task 3: Voice manager, OSC API and live engine (PRD Task 1.3)

**Files:**
- Create: `sc/engine/voices.scd`, `sc/engine/osc_api.scd`, `sc/engine/main.scd`, `tools/osc_phrase.py`
- Modify: `tests/sc/conftest.py` (add `engine`)
- Test: `tests/sc/test_osc_api.py`

**Interfaces:**
- Consumes: the builders and config from Tasks 1–2; `tools.sc_paths.spawn_sclang(script, *args, ready, timeout) -> Popen`; `free_udp_port()` in `tests/conftest.py`.
- Produces:
  - The live engine: `sclang sc/engine/main.scd`.
    - Env: `AS_REPLY_PORT` (default `~asReplyPort`) and `AS_TEST=1` (enables the test API).
    - Prints `AS_ENGINE_READY` once ready, or `AS_ENGINE_WRONG_PORT <port>` (then exit 1) when `NetAddr.langPort != 57120`.
    - Every reply goes to `127.0.0.1:<reply port>`, never to the sender's port.
  - Test API (`AS_TEST=1` only), with acknowledgements so tests never sleep blindly:
    - `/as/test/record s path` → once recording has started (after `s.prepareForRecord` + `s.sync`), sends `/as/test/recording s path`. Format: WAV float.
    - `/as/test/stop` → `/as/test/stopped s path` once the file is closed.
    - `/as/test/seed i base i n`: seeds live plucks like NRT (`seed = base + 1000·id + n`); `n` restarts every string's pluck count; base −1 turns seeding off.
    - `/as/test/reset`: all free, expression and params back to defaults, default preset, seeding off. Replies `/as/test/reset_done`.
    - `/as/test/quit`: frees all, `s.quit`, then `0.exit`.
  - Fixture `engine` (module scope): spawns the engine with a free reply port and yields an object with:
    - `send(address, *args)`: a python-osc client to 57120;
    - `wait(address, timeout=1.0) -> list`: the next message at that address;
    - `collect(address, seconds) -> list[tuple[float, list]]`: arrival time and args;
    - `record(path)` / `stop() -> np.ndarray`;
    - `log() -> str`: all sclang output so far.
    An autouse fixture in `test_osc_api.py` and `test_engine_load.py` sends `/as/test/reset` and waits for `reset_done` before each test.
  - `tools/osc_phrase.py`: `play(phrase_json: Path, host="127.0.0.1", port=57120, preset: str | None = None) -> None`, plus the CLI `osc_phrase.py <phrase.json> [--preset NAME]`. It maps phrase ops to Appendix B messages (`new` sends length 0.0) at the phrase's times.

Engine decisions the PRD leaves open:
- **Strings.** An `IdentityDictionary` of id → `(midi, pan, node, count)`.
- **Live voices.** A `List` of Synths, oldest first. A voice leaves the list when it ends (`onFree`, after `NodeWatcher.register`) or when it is stolen. `onFree` clears `node` only if the string still points at that synth.
- **Unknown id.** `pluck`, `tune`, `pan`, `mute` and `free` for an id never sent with `new` reply `/as/error "<address>: unknown id <id>"`. A known string with no ringing voice is **not** an error: `mute` is a no-op, and `tune`/`pan` just store the value.
- **Validation.** Accept `Integer` or `Float` for every numeric argument. Reject a non-number, a missing arg, NaN or ±Inf with `/as/error "<address>: <reason>"`. Clamp to Appendix B's ranges, which are drawn from config.
- **Params.**
  - `master` is a multiplier (0–2, default 1) on the preset's own `master`, and persists across preset switches.
  - `room_mix` (0–0.4) overrides the preset's value until the next preset switch.
  - `pan_width` (0–1, default 1) scales every pan sent to a voice.
  - `fx_reply` sets the FX `replyRate` to `~asFxReplyHz` or 0.
  - `level_reply` sets `levelRate` to `~asLevelReplyHz` or 0; the engine forwards `/as_level` as `/as/level`.
- **`/as/hello proto`** always replies `/as/ready ~asProtocolVersion <preset> <s.sampleRate.asInteger>`. A mismatched `proto` also sends `/as/error`.
- **Boot.** Boot at 48 kHz. If that fails, retry with `sampleRate = nil` (PRD risk table); `/as/ready` reports the real rate.
- **Preset swap** (PRD Task 1.3 step 3). All mute (35 ms) → the old FX `gate` 0 → the new FX at the tail of the FX group, with the current `depth, w, lfoOn, div, bpm`, the master multiplier and the reply rates.

- [ ] **Step 1: Write the failing tests.** All the PRD's Task 1.3 tests, in `tests/sc/test_osc_api.py`, plus these:
  - Review Focus 1, `test_messages_after_voice_ended_are_quiet`: new 1 at midi 84 → pluck force 0.3 → wait until `/as/stats?` voices == 0 (≤ 20 s) → tune, pan, mute. No `/as/error` within 0.3 s, and `"FAILURE"` not in `engine.log()`.
  - Review Focus 2, `test_int_args_accepted_for_floats`: `/as/string/new 7 62 0 0` and `/as/string/pluck 7 0 1` all sent as ints, and `/as/bend -2` as an int. No `/as/error`; `fx_state` bend ≈ −2 within 0.2 s.
  - Review Focus 3, `test_engine_refuses_wrong_port` (in `tests/sc/test_engine_ports.py`, which uses no `engine` fixture, so 57120 is free when it runs): hold UDP 57120 open from the test, spawn the engine, and expect `AS_ENGINE_WRONG_PORT` with exit code 1.
  - Review Focus 4, `test_engine_boots_twice` (in `test_engine_ports.py`): spawn → `/as/test/quit` → spawn again → `/as/hello` answered.
  - Review Focus 5, `test_preset_switch_no_pop`:
    - record; pluck midi 48, 55 and 60; `/as/wobble 1 2`; switch to `electric_C_brostep` at +1.0 s; stop.
    - Assert `retune_transient_db(w, [t_switch])[0] <= 6`: a pop is a burst of energy above 6 kHz, and that metric already measures exactly that.
    - `t_switch` is the time of the switch within the recording, from the record ack.
  - `test_ready_sent_on_boot`: the fixture's first message is an unsolicited `/as/ready` (P1-R01).
  - In `test_bend_bends_all_ringing_voices`, pan midi 60 to −1 and 67 to +1, and measure each channel alone (`pitch_cents_error(w[:, :1], …)` and `w[:, 1:2]`), so pYIN sees one note at a time.
- [ ] **Step 2: Run.** `.venv/bin/pytest tests/sc/test_osc_api.py tests/sc/test_engine_ports.py -q`. Expected: FAIL (no engine).
- [ ] **Step 3: Implement** `voices.scd`, `osc_api.scd`, `main.scd`, the `engine` fixture and `osc_phrase.py`. `main.scd` loads config → presets → synthdefs → voices → osc_api, boots, `s.sync`, builds and sends all defs, creates the voices group (head) and the FX group (after it), starts the default FX, then prints `AS_ENGINE_READY` and sends `/as/ready`.
- [ ] **Step 4: Run.** `.venv/bin/pytest tests/sc -q -m "not slow"`. Expected: all pass, and `grep -c FAILURE` over the saved sclang log (the fixture writes it to `out/engine.log`) is 0.
- [ ] **Step 5: Commit.** `feat(sc): live engine, voice manager, OSC API v1 with expression`

### Task 4: CPU, robustness and voice lifetime (PRD Task 1.4)

**Files:**
- Test: `tests/sc/test_engine_load.py`
- Modify: `sc/engine/*` only if a test fails (see the PRD's order: hardware buffer, then JPverb `size`, never the amp)

**Interfaces:**
- Consumes: the `engine` fixture, `/as/stats?`.
- Produces: the CPU and lifetime numbers for the gate report.

- [ ] **Step 1: Write the failing tests.** The PRD's four tests (`test_voices_free_after_decay` marked `slow`). CPU tests send `/as/stats?` 1 s after the last pluck and read `avgCPU` from `/as/stats`. In `test_flood_500_msgs_no_crash`, ping RTT is measured from send to `/as/pong`, and the voice cap still holds afterwards.
- [ ] **Step 2: Run.** `.venv/bin/pytest tests/sc/test_engine_load.py -q`. Expected: FAIL or pass (the PRD allows either).
- [ ] **Step 3: Fix until green**, in the PRD's order. Record any change in the gate report.
- [ ] **Step 4: Run the whole suite.** `.venv/bin/pytest -q`. Expected: all pass, Phase 0's 14 included.
- [ ] **Step 5: Commit.** `test(sc): load, robustness and voice lifetime`

### Task 5: Evidence, listening sign-off and Gate G1 (PRD Task 1.5)

**Files:**
- Create: `tools/g1_metrics.py`; `docs/gates/G1/GATE_REPORT.md` (from `docs/gates/GATE_REPORT_TEMPLATE.md`), `docs/gates/G1/*.txt` (pytest logs, stats), `docs/gates/G1/metrics.md`, `docs/gates/G1/live_electric_B.wav`

**Interfaces:**
- Consumes: the cached renders in `out/renders/`, `tools/audio_metrics.py`, `reference/spike_analysis/calibration.json`, `tools/osc_phrase.play`.
- Produces: `tools/g1_metrics.py` prints a Markdown table: one row per `calibration.json` key, with the measured value next to it. It recomputes the same quantities as `electric_metrics.py`, from the engine's renders.

- [ ] **Step 1:** Run each gate command from PRD §4 and save its output to `docs/gates/G1/` (`pytest_render.txt`, `pytest_expression.txt`, `pytest_osc_api.txt`, `pytest_load.txt`, the `/as/stats` output, and `ping_rtt.txt`, using `tools/osc_ping.py` against the live engine).
- [ ] **Step 2:** Run `.venv/bin/python tools/g1_metrics.py > docs/gates/G1/metrics.md`. Check every row is near its calibration value.
- [ ] **Step 3:** Start the engine, play `audition.json` with `tools/osc_phrase.py` while `/as/test/record` writes `docs/gates/G1/live_electric_B.wav`. `.gitignore` excludes `*.wav`, so add `!docs/gates/G1/*.wav`.
- [ ] **Step 4:** Write `GATE_REPORT.md`: results table per PRD §4, measured numbers next to `calibration.json`, deviations (the `render` return type, the test API additions, any `master` change), and "Questions for COBRA".
- [ ] **Step 5:** Commit: `docs(gates): G1 evidence and report`.
- [ ] **Step 6:** Ask COBRA to listen: `live_electric_B.wav` vs `docs/refs/audio/reference_engine_electric_B.wav`, and DEC-17 (the +5 dB growl makeup) against `audition_electric_B_amp_per_string.wav`. Record the verdict and the sign-off in the report.
