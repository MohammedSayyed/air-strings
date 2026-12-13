# Gate G1 report: Sound engine

**Date:** 2026-12-09 · **Machine:** MacBook Pro M1 Pro · **TD build:** not used in Phase 1 · **SC version:** 3.14.1 (DEC-24; 3.13.0 until the upgrade) with sc3-plugins 3.13.0 · **Commit:** branch `phase-1-sound-engine`, the commit that adds this report

**Status: GREEN, signed off by COBRA on 2026-12-09. Phase 1 is complete.** Every check passes on SuperCollider 3.14.1, and COBRA has re-listened to the 3.14.1 take: same instrument. Decided 2026-12-09: DEC-17 keeps the +5 dB makeup; DEC-23 stamps OSC at 30 ms; DEC-24 moves to SuperCollider 3.14.1. Live timing passed 10 of 10 runs. The full suite's last run on 3.14.1: 91 passed, 1 failed. The failure was the marginal no-pop test (deviation 15), which passed on its re-run.

## Result
| Check (from the phase PRD §4) | Method / evidence file | Result | Notes |
|---|---|---|---|
| Tone metrics (NRT) | `.venv/bin/pytest tests/sc/test_render_metrics.py -q` → `pytest_render.txt` | PASS | 28 passed on 3.14.1 (27 + the onset/cliff detectors, deviation 13). Preset C's dynamics peak threshold is 8 dB, not 9 (deviation 1). |
| Expression metrics (NRT) | `.venv/bin/pytest tests/sc/test_expression_metrics.py -q` → `pytest_expression.txt` | PASS | 8 passed on 3.14.1 |
| Live API | `.venv/bin/pytest tests/sc/test_osc_api.py tests/sc/test_engine_ports.py tests/test_osc_phrase.py -q` → `pytest_osc_api.txt` | PASS | 31 passed, 1 skipped on 3.14.1 (the LAN test, see deviation 10; it ran and passed in the full suite); 0 `FAILURE` lines in the sclang log. Protocol v2. Tests are latency-tolerant (deviation 2). |
| Load + lifetime | `.venv/bin/pytest tests/sc/test_engine_load.py -q` (includes `slow`) → `pytest_load.txt`, `live_evidence.txt` | PASS | On 3.14.1: avgCPU 12.5 % at 24 voices (< 35 %), 21.4 % at 48 (< 50 %). The flood survives. Voices back to 0 after 13.2 s (≤ 20 s). |
| Latency (engine) | `/as/ping` RTT with the engine running (`live_evidence.txt`); onset test | PASS (sclang only) | ping avg 1.00 ms (< 5 ms); onset ≤ 8.5 ms including the 4 ms limiter (≤ 10 ms). Neither number covers scsynth's command path; Live timing does. |
| Live timing (DEC-23) | `.venv/bin/pytest tests/sc/test_live_timing.py -q`, 5 runs in a row → `pytest_live_timing.txt` (from `live_timing_runs.py`) | **PASS: 5 of 5 on 3.14.1** | No scsynth bundle late in any run; load average 3.6–4.3. The pre-upgrade test on 3.14.1 also passed 5 of 5, at load average 9–13 (`pytest_live_timing_sc3141.txt`). On 3.13.0 the quiet-machine run passed 2 of 5 (`pytest_live_timing_sc3130.txt`), with stalls of 12 ms to 1.8 s; see question 3. |
| Listening | `live_electric_B.wav` (re-recorded on 3.14.1, stamped) vs `docs/refs/audio/reference_engine_electric_B.wav` | PASS | COBRA, 2026-12-09: the 3.13.0 take and then the 3.14.1 take are both the same instrument. DEC-17 confirmed (+5 dB makeup kept). |
| Evidence | `docs/gates/G1/` | PASS | pytest logs, `doctor.txt`, `metrics.md`, `live_evidence.txt` (+ `live_evidence.py`), `live_electric_B.wav`, `timing_diagnosis_0ms.txt`, `_30ms.txt` and `_30ms_sc3141.txt` (+ `timing_diagnosis.py`), `pytest_live_timing*.txt` (+ `live_timing_runs.py`), `scsynth_threads.txt` |
| Sign-off | COBRA | PASS | Signed off 2026-12-09 |

## Measurements
- **The port against the reference engine** (`metrics.md`, from `.venv/bin/python -m tools.g1_metrics`, 50 numbers next to `calibration.json`):
  - **On 3.13.0** (commit `7fedde0`'s `metrics.md`), all but one agreed within 0.03. Examples: loudness B −17.995, A −17.905, C −17.872 LUFS; chord clarity B −138.6 dB, A +2.1 dB; mute at 60 ms 69.7, 98.5 and 88.8 dB; pitch +0.31 cents; wobble rates exact. The exception, growl mean level vs off (−0.30 vs −0.14 LU), is a measurement difference: `segment_lufs` uses 0.4 s loudness blocks on that 3 s span, the reference script 0.2 s.
  - **On 3.14.1** (DEC-24), 26 of 50 differ by more than 0.03, and every G1 threshold still passes. Largest: B mute drop at 60 ms on C4 +2.66 dB (101.1 vs 98.5); whammy ramp +1.93 cents; 2 s decays on A♭5/A♭6 +0.9 / +1.1 dB; C's dynamics spreads +0.5 / +0.9 dB; loudness B −17.95, A −18.03, C −17.79 LUFS (±0.13). Pitch, chord clarity, chug gaps and wobble rates are unchanged.
  - **Why:** 3.14 fixed how several UGens compute their first sample (`EnvGen`, `IEnvGen`, `Phasor`; CHANGELOG). sclang's seeded random numbers are identical in both versions. The doctor's raw one-second pluck, which has no limiter, now peaks at 1.75 (1.04 on 3.13.0): the pick envelope's 0.2 ms first segment starts hotter. The engine's limiter holds the audition's true peak at −3.36 dBTP (−3.26 on 3.13.0).
- **Live engine on 3.14.1** (`live_evidence.txt`):
  - `/as/ping` RTT avg 1.00 ms, p95 2.75;
  - `/as/test/sync` RTT p50 9.0 ms, p95 17.4, max 20.1. On 3.13.0 it reached 0.4–1.2 s under load;
  - CPU: 24 voices avgCPU 12.5 % (peak 14.8); 48 voices 21.4 % (peak 24.0);
  - six probe notes free themselves within 13.2 s.
- **Live recording on 3.14.1** (stamped timing, sample 0 = the phrase's t = 0):
  - no `/as/error` and no late bundle during the take;
  - the opening E♭2's onset is at 0.208 s, the same as the offline render; its pitch is +0.3 cents;
  - chug gaps are 34.1–35.9 dB, against 34.6–36.0 dB offline;
  - −17.88 LUFS and −3.19 dBTP; the reference measures −17.99 LUFS and −3.26 dBTP.
- **Timing diagnosis on 3.13.0** (`timing_diagnosis.py`; `timing_diagnosis_0ms.txt` unstamped, `timing_diagnosis_30ms.txt` stamped; 3.14.1 in question 3). Each takes `mute.json` three times and splits each event's error by layer:

  | Layer | Unstamped (latency 0) | Stamped (30 ms) |
  |---|---|---|
  | Python send late (macOS timer coalescing) | p50 4.0, max 10.0 ms | p50 4.5, max 5.7 ms |
  | Send → sclang handler | p50 0.4, max 2.9 ms | p50 0.3, max 3.3 ms |
  | Audio vs offline render | p50 15.0, p95 34.7, max 64.0 ms | p50 **0.0**, p95 63.4, max 115 ms |
  | scsynth command path | p50 10.6, max 54.2 ms | 11 bundles 16–447 ms past their stamp |

  Load average was 17–19 during the takes. Unstamped runs earlier the same day put single plucks 0.2–0.6 s late and merged chugs.

## Deviations from the PRD
1. **Preset C's dynamics test uses an 8 dB peak threshold** (COBRA, 2026-12-09). The reference engine itself measures 8.2 dB for C (`calibration.json`), so the PRD's 9 dB could never pass without changing C's sound. B keeps 9 dB, and both keep the 15 dB "later" threshold. The PRD's test block is updated to match.
2. **The live tests are latency-tolerant** (COBRA, 2026-12-09). On this Mac, scsynth sometimes takes hundreds of ms to process a command and reply (question 3), so Python's clock can't say where an event lands in a recording. The tests therefore:
   - wait for the engine to confirm each change (`/as/test/sync`, or the `fx_state` that shows it);
   - find events in the audio itself (a held note in the pitch track, a cliff in the level);
   - take tempo and stream rates from the server's beat field.

   The PRD's thresholds are unchanged. Two timing clauses are not asserted: growl "within 100 ms" and wobble minima "± 1 control block" (which a 60 Hz reply can't resolve). `/as/ready` keeps its "within 1 s", because sclang answers it without scsynth. The wobble is checked more strictly instead: `w_eff` must equal the LFO computed from `beat` in every message, to within 0.01.

   **Since DEC-23, timing is tested** in `tests/sc/test_live_timing.py` (deviation 11). With stamped commands, a recording can start exactly at a phrase's t = 0, so onsets are checked against phrase times. A command that reaches scsynth more than 30 ms late shows up as a late onset or a short chug gap.
3. **Test-only API additions** (`AS_TEST=1` only, not in Appendix B):
   - `/as/test/sync` replies after `s.sync`;
   - `/as/test/kill_voices` frees the voices behind the voice manager's back, to make Review Focus 1's race deterministic;
   - `/as/test/reset` and `/as/test/quit`;
   - `/as/test/record` and `/as/test/stop` from P1-R10 acknowledge when they're done. `/as/test/seed` takes `i base, i n` (base −1 = off; `n` restarts every string's pluck count), sends no acknowledgement, and has no test yet.
4. **Voice `n_set`s go in a bundle led by `/error -1`.** On a loaded machine, a voice's "ended" notice can reach sclang over a second late, and no bookkeeping can close that window. Setting a voice that already ended is harmless, since it's silent, and this way it posts no `FAILURE`. The bookkeeping still clears the node when the notice arrives. Test: `test_set_on_voice_whose_end_notice_is_late_is_quiet` (it failed with `FAILURE` before the change).
5. The **FX tempo clamp** uses Appendix B's 60–200 BPM (`~asTempoRange`) instead of the reference's 40–300. No phrase leaves 60–200, and the renders match the reference.
6. The `render` test fixture returns the audio array, not a `Path`: the PRD's own tests index it as audio.
7. `tools/sc_paths.spawn_sclang` gained an optional `env` and keeps its output in `proc.lines` (backward compatible). NRT rendering moved to `tools/nrt.py`, so `tools/g1_metrics.py` and the tests share one render cache.
8. **Tests beyond the PRD list:** unknown preset, `/as/level` streaming, `/as/all/free`, `tools/osc_phrase.py`, plus the plan's five Review Focus tests.
9. **Test isolation:** `/as/test/reset` waits for the chokes to finish before starting the new FX synth, so no reverb tail from one test leaks into the next.
10. **Fixed after the branch review:**
    - The engine opens no audio input (`numInputs: 0`). An unused mic input can stop scsynth booting when its rate differs from the output's (Bluetooth headsets), and asks for microphone permission. Test: `test_engine_opens_no_audio_input`.
    - The OSC API accepts messages from 127.0.0.1 only (Appendix B), because sclang listens on every interface. Test: `test_messages_from_other_hosts_are_ignored`. **It skips on this Mac:** sclang never receives LAN-sourced packets here, though plain Python does, so something on this machine already filters them (probably the security agent). The fix matters on machines without that filter, such as the Windows laptop.
11. **Stamped bundles, protocol v2** (DEC-23, COBRA, 2026-12-09).
    - TD → SC messages go in bundles stamped send time + `OSC_LATENCY_MS`: 30 ms, new in Appendix C and `Config`.
    - The engine sends every server command a handler makes with that same stamp (`~asAt` in `osc_api.scd`). Voice sets send their own bundle with the same stamp, so `/error -1` still covers only them.
    - Plain messages and late bundles play at once, as before.
    - `PROTOCOL_VERSION` goes from 1 to 2 in the engine, Appendix B, the brief and the Phase 3 PRD. The Phase 3 PRD also gets the bundle-sending requirement and a test for it.
    - `tools/osc_phrase.py` sends this way, and `play(start=…)` makes a phrase's t = 0 sound at a chosen time.
    - Test: `test_mute_phrase_plays_on_time_live`. With latency 0 it failed 3 of 3 takes (merged chugs; plucks 218 and 580 ms late; even the cleanest take +16 … +23 ms). With 30 ms see the Live timing row.
12. **The first live take had no opening E♭2.**
    - `audition.json` puts that note on string 0. Appendix B ids are positive, so the engine answered `/as/error`, and `osc_phrase` never read the reply.
    - `osc_phrase` now sends phrase id + 1 (`tests/test_osc_phrase.py`), and `live_evidence.py` prints any `/as/error` during the take.
    - The fixtures stay verbatim, because their ids seed the NRT renders.
13. **More test-only API and tools:**
    - `/as/test/timing i` logs `AS_RX <address> <ms after the stamp>` for each command that reaches sclang (`test_timing_log_reports_when_commands_reach_sclang`).
    - A stamped `/as/test/record` starts at its stamp, so sample 0 is that time. The engine prints `AS_REC_LATE` if the file wasn't ready by then.
    - `tools/audio_metrics` gained `onsets` and `cliffs`. `test_onset_and_cliff_detectors_on_exact_timing` pins them on the offline render, where they read +3 … +9 ms (onsets) and +15 … +20 ms (cliffs) late.
14. **SuperCollider 3.14.1** (DEC-24, COBRA, 2026-12-09).
    - `/Applications/SuperCollider.app` is now 3.14.1 (notarized; checksum checked against GitHub). 3.13.0 is kept at `/Applications/SuperCollider-3.13.0.app`. sc3-plugins stay 3.13.0, and they load and pass on 3.14.1.
    - The doctor requires 3.14.1 or a later 3.14.x (`version_verdict`, `test_version_verdict_requires_3_14_1`). Its SC rows pass (`doctor.txt`). Its OSC row fails only while the Phase 2 TouchDesigner holds port 7401.
    - The render cache key now includes the SC version (`sc_paths.sc_version`, `tests/test_nrt_cache.py`). Before, a new SuperCollider would have reused the old version's renders.
    - The brief (toolchain, DEC-08 superseded, DEC-24), the Phase 0 install steps, the Phase 1 tech stack and the README name 3.14.1. The G0 report and the Phase 0/1 plans stay as they were written.
    - The Windows laptop needs SuperCollider 3.14.1 too.
15. **Finding: the no-pop test (RF5, `test_preset_switch_no_pop`) is marginal on both versions.**
    - Six takes each scored −2.2 … 6.0 on 3.13.0 and −2.2 … 4.8 on 3.14.1, against a limit of 6. It failed once in the 3.14.1 full suite (6.003).
    - In a 3.13.0 take that scored 6.0, there was no isolated burst: the high-frequency level followed the growl and wobble, then dropped with the mute.
    - In another take, the test's cliff detector locked onto a wobble dip at 0.49 s instead of the switch.
    - The threshold is unchanged. The test needs its own look: it could find the switch from a stamped command time now that recordings can start at a stamp.

## Questions for COBRA
1. **Listening sign-off (P1-R14).** Please play `docs/gates/G1/live_electric_B.wav` against `docs/refs/audio/reference_engine_electric_B.wav` (the target). Is it "the same instrument"?
   - The take was re-recorded on 2026-12-09 with stamped timing.
   - The earlier take lacked the opening E♭2 (deviation 12), and its chugs ran together.
   - This one opens with the E♭2 at 0.208 s, like the reference, and its chugs stop like the offline render's.
   - The NRT renders are numerically identical to the reference (`metrics.md`).

   **Decided (COBRA, 2026-12-09): same instrument** (the 3.13.0 take).

   **Re-listen requested:** DEC-24 moved the engine to SuperCollider 3.14.1, which shifts the renders slightly (Measurements). `live_electric_B.wav` is now the 3.14.1 take. Is it still the same instrument as `reference_engine_electric_B.wav`?

   **Decided (COBRA, 2026-12-09): same instrument** (the 3.14.1 take).
2. **DEC-17: the growl makeup (+5 dB, ×1.78).** Confirm or change it, against `audition_electric_B_amp_per_string.wav`, the version you picked. Growl spans (depth > 0.5, 9.85–12.8 s and 13.0–17.45 s), measured against the same file's plain playing (0.2–3.4 s):

   | File | Growl vs plain playing |
   |---|---|
   | Live take | +0.4 LU (−20.7 vs −21.1 LUFS) |
   | Reference engine | +0.5 LU (−20.2 vs −20.7) |
   | The audition you picked | −6.2 LU (−21.0 vs −14.8) |

   With the makeup, the growl holds the plain level. Without it (×1), the growl drops about 5 dB, close to your pick.

   **Decided (COBRA, 2026-12-09): keep the +5 dB makeup.** DEC-17 is Final in the brief.
3. **scsynth's command delay: cause found. The 30 ms stamps hide most of it, but not all.**
   - **Where the delay is:**
     - Python's sends wake 3–10 ms late (timer coalescing).
     - sclang handles each command within 3 ms of the send (p95 1.5 ms).
     - The delay is in scsynth, between sclang's send and the server's scheduler. sclang forwarded every stamped command within 3.3 ms, and scsynth itself reported those bundles 16–447 ms past their stamps.
     - `/as/ping` (sclang only) stayed under 9 ms while `/as/test/sync` (through scsynth) reached 0.4–1.2 s.
   - **The machine during the takes:**
     - load average 12–27 on 10 cores;
     - Low Power Mode off;
     - App Nap off (scsynth also disables it itself).
   - **Biggest CPU users:**
     - TouchDesigner, 47–116 %, and once two instances;
     - Spotlight: `mds_stores` up to 80 %, plus several `mdworker_shared`. It indexes the WAVs the tests write inside the repo;
     - WindowServer, about 40–47 %;
     - VS Code, 25–40 %;
     - the ManageEngine agent, up to 31 %;
     - `trustd`, up to 28 %;
     - the camera daemon, 16 % while the camera was on.
   - **Mechanism, confirmed** (`scsynth_threads.txt`): `sudo taskinfo` shows scsynth 3.13.0's UDP command thread (`asioFunction`) and its reply thread at base priority **0**, the lowest a normal thread can have (the audio threads are real-time 97, ordinary threads 31). On a busy core, every normal app runs before them. The cause is in 3.13.0's source: `asioFunction` calls `nova::thread_set_priority(…)`. SuperCollider 3.14.1 removed that call ("on macOS we just keep the default thread priority").
   - **With 30 ms stamps:**
     - the typical event is exact (p50 0.0 ms);
     - the live timing test passed 4 of 7 runs at load 17–21;
     - the three failures were one mute 68 ms past its stamp (17.6 dB chug gap), a 0.38 s stall, and a 0.48–0.76 s stall;
     - one diagnosis take had stalls of 0.26–0.45 s;
     - stalls that long can't be absorbed by any latency short enough to play through.
   - **Options:**
     - (a) Keep 30 ms and make G1's live timing a quiet-machine check: one TouchDesigner, the repo's `out/` excluded from Spotlight (System Settings → Spotlight → Privacy), nothing heavy in the background.
     - (b) Raise `OSC_LATENCY_MS` toward 60 ms. That absorbs mid-size stalls, and adds that much to every gesture.
     - (c) Chase the thread priority: the root check, then a patched scsynth or supernova.

     I recommend (a) plus the root check.

   **Decided (COBRA, 2026-12-09): option (a).** `OSC_LATENCY_MS` stays 30 ms. The PRD's G1 row now says: 5 runs in a row pass on a quiet machine. The test's failure message gives the load average and scsynth's `late` reports. The root check (`sudo taskinfo --threads <scsynth pid>`) is optional, for the record.

   **Result of option (a):** the quiet-machine run passed 2 of 5 (`pytest_live_timing_sc3130.txt`). **Proposal:** run the same five on SuperCollider 3.14.1, installed next to 3.13.0 and selected with `SCLANG`, after checking its threads with `ps -M`. If they pass, upgrade the project to 3.14.1 as a new DEC, after re-running the NRT metrics against `calibration.json` with the render cache cleared. 3.14's release notes say sc3-plugins 3.13 still work.

   **SuperCollider 3.14.1 test** (COBRA approved the test, 2026-12-09). Installed next to 3.13.0 at `~/Applications/SuperCollider-3.14.1/`; checksum checked against GitHub; notarized. Selected with `SCLANG`; the project still uses 3.13.0.
   - **Threads:** no scsynth thread runs at priority 0 any more. On 3.13.0 three did. The UDP and reply threads now run at the default 31.
   - **Live timing:** **5 of 5 runs passed, with no late bundles** (`pytest_live_timing_sc3141.txt`). That was at load average 9–13, with TouchDesigner at 45–113 % and a VS Code helper at 137 %.
   - **Timing diagnosis, stamped 30 ms** (`timing_diagnosis_30ms_sc3141.txt`, load average 12–16):

     | Measure | 3.13.0 | 3.14.1 |
     |---|---|---|
     | Audio error | p95 63, worst 115 ms | p95 5, worst 5 ms |
     | Late bundles | 11, by 16–447 ms | 0 |
     | `/as/test/sync` round trip | p95 60, worst 552 ms | p95 16, worst 31 ms |

   - **Sound:** this changes the numbers slightly (renders in a scratch cache; after the upgrade, `metrics.md`).
     - All 36 NRT tone and expression tests still pass.
     - 25 of 50 metrics now differ from `calibration.json` by more than 0.03: loudness ±0.13 LU, true peak up to 0.38 dB, 2 s decay and mute drops up to +2.6 dB, dynamics spreads up to +0.9 dB, whammy ramp +1.9 cents. Pitch and the wobble rates are unchanged.
     - sclang's seeded random numbers are identical in both versions. The shift comes from 3.14's fixes to UGen initialization samples (`EnvGen`, which drives the 0.2–0.8 ms pick envelope; `IEnvGen`, the growl formants; `Phasor`, the beat clock), listed in its CHANGELOG.

   **Decided (COBRA, 2026-12-09): upgrade to SuperCollider 3.14.1 (DEC-24, deviation 14).** After the upgrade, the official five runs passed 5 of 5 with no late bundles (`pytest_live_timing.txt`). That makes 10 of 10 on 3.14.1.

## Sign-off
- [x] COBRA has re-listened to the 3.14.1 take (question 1) and approves this gate. DEC-17 (question 2) and the stalls (question 3, DEC-24) are decided. Signature / date: COBRA, 2026-12-09
