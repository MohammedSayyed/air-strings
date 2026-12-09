# Gate G1 report: Sound engine

**Date:** 2026-12-09 · **Machine:** MacBook Pro M1 Pro · **TD build:** not used in Phase 1 · **SC version:** 3.13.0 (sc3-plugins 3.13.0) · **Commit:** branch `phase-1-sound-engine`, the commit that adds this report

**Status: every automated check passes. Waiting for COBRA's listening sign-off and DEC-17 (questions 1 and 2).**

## Result
| Check (from the phase PRD §4) | Method / evidence file | Result | Notes |
|---|---|---|---|
| Tone metrics (NRT) | `.venv/bin/pytest tests/sc/test_render_metrics.py -q` → `pytest_render.txt` | PASS | 27 passed. Preset C's dynamics peak threshold is 8 dB, not 9 (deviation 1). |
| Expression metrics (NRT) | `.venv/bin/pytest tests/sc/test_expression_metrics.py -q` → `pytest_expression.txt` | PASS | 8 passed |
| Live API | `.venv/bin/pytest tests/sc/test_osc_api.py tests/sc/test_engine_ports.py -q` → `pytest_osc_api.txt` | PASS | 28 passed, 1 skipped (the LAN test, see deviation 10); 0 `FAILURE` lines in the sclang log. Tests are latency-tolerant (deviation 2). |
| Load + lifetime | `.venv/bin/pytest tests/sc/test_engine_load.py -q` (includes `slow`) → `pytest_load.txt`, `live_evidence.txt` | PASS | avgCPU 12.7 % at 24 voices (< 35 %), 24.2 % at 48 (< 50 %). The flood survives. Voices back to 0 after 13.8 s (≤ 20 s). |
| Latency (engine) | `/as/ping` RTT with the engine running (`live_evidence.txt`); onset test | PASS (sclang only) | ping avg 1.73 ms (< 5 ms); onset ≤ 8.5 ms including the 4 ms limiter (≤ 10 ms). **Neither number covers scsynth's command path:** `/as/ping` is answered by sclang alone, and the onset test is NRT. That path is ungated, and it is what lags on this Mac (question 3). |
| Listening | `live_electric_B.wav` vs `docs/refs/audio/reference_engine_electric_B.wav` and `audition_electric_B_amp_per_string.wav` | pending | COBRA (questions 1 and 2) |
| Evidence | `docs/gates/G1/` | PASS | pytest logs, `metrics.md`, `live_evidence.txt` (+ `live_evidence.py`), `live_electric_B.wav` |
| Sign-off | COBRA | pending | |

## Measurements
- **The port matches the reference engine.** `metrics.md` (from `.venv/bin/python -m tools.g1_metrics`) puts 51 numbers next to `calibration.json`, and all but one agree within 0.03. Examples:
  - loudness: B −17.995, A −17.905, C −17.872 LUFS;
  - chord clarity: B −138.6 dB, A +2.1 dB;
  - mute at 60 ms: 69.7, 98.5 and 88.8 dB;
  - pitch error: +0.31 cents;
  - wobble rates exact.
  The exception, growl mean level vs off (−0.30 vs −0.14 LU), is a measurement difference: `segment_lufs` uses 0.4 s loudness blocks on that 3 s span, the reference script 0.2 s.
- **Live engine, under a load average of 26** (`live_evidence.txt`):
  - `/as/ping` RTT avg 1.73 ms, p95 5.02;
  - CPU: 24 voices avgCPU 12.7 % (peak 15.7); 48 voices 24.2 % (peak 29.5);
  - six probe notes free themselves within 13.8 s.
- **Live recording:** `live_electric_B.wav` measures −17.73 LUFS and −2.94 dBTP. The reference target measures −17.99 LUFS and −3.26 dBTP. Live plucks are humanised without a seed, so a small difference is expected (PRD: unseeded renders measured −18.3 … −18.7).
- **scsynth command delay** (`/as/test/sync` round trip): p50 12.6 ms, p95 38.5, max 495 in the evidence run. Earlier the same day: up to 200 ms median and 1.5 s worst. See question 3.

## Deviations from the PRD
1. **Preset C's dynamics test uses an 8 dB peak threshold** (COBRA, 2026-12-09). The reference engine itself measures 8.2 dB for C (`calibration.json`), so the PRD's 9 dB could never pass without changing C's sound. B keeps 9 dB, and both keep the 15 dB "later" threshold. The PRD's test block is updated to match.
2. **The live tests are latency-tolerant** (COBRA, 2026-12-09). On this Mac, scsynth sometimes takes hundreds of ms to process a command and reply (question 3), so Python's clock can't say where an event lands in a recording. The tests therefore:
   - wait for the engine to confirm each change (`/as/test/sync`, or the `fx_state` that shows it);
   - find events in the audio itself (a held note in the pitch track, a cliff in the level);
   - take tempo and stream rates from the server's beat field.

   The PRD's thresholds are unchanged. Two timing clauses are not asserted: growl "within 100 ms" and wobble minima "± 1 control block" (which a 60 Hz reply can't resolve). `/as/ready` keeps its "within 1 s", because sclang answers it without scsynth. **No G1 check gates scsynth's command latency** (see question 3). The wobble is checked more strictly instead: `w_eff` must equal the LFO computed from `beat` in every message, to within 0.01.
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

## Questions for COBRA
1. **Listening sign-off (P1-R14).** Please play `docs/gates/G1/live_electric_B.wav` against `docs/refs/audio/reference_engine_electric_B.wav` (the target). Is it "the same instrument"? The NRT renders are numerically identical to the reference (`metrics.md`). The live take adds unseeded humanising and live timing.
2. **DEC-17: the growl makeup (+5 dB, ×1.78).** Confirm or change it, against `audition_electric_B_amp_per_string.wav`, the version you picked. That audition has the growl about 5 LU lower.
3. **scsynth's command delay on this Mac.** Commands pass through scsynth's ordinary-priority network thread, which starves under load:
   - **Measured:** median 12–200 ms, worst 0.5–1.5 s, versus under 1 ms on an idle machine.
   - **Causes:** the load average was 16–28 all day. The biggest users were TouchDesigner (Phase 2), a ManageEngine security agent, `trustd` and Spotlight. The eqMac virtual output device made it 3–4× worse; you quit eqMac.
   - **Already changed:** `NSAppSleepDisabled` is set for `net.sourceforge.supercollider`, with your approval. It helped a little.
   - **Effect:** none on the NRT metrics or on G1's gates. Phase 5's latency budget (gesture → sound ≤ 100 ms) can't be met under this load, though.
   - **Not gated in G1:** `/as/ping` (the G1 latency row) is answered by sclang alone, so it can't see this delay. The only data are the reported `/as/test/sync` round trips in `live_evidence.txt`.
   - **Proposal:** before Phase 5, measure the `/as/test/sync` round trip with eqMac off and background load closed, and make it a gate (for example p95 < 10 ms). If spikes remain on a quiet machine, look at the security agent first.
   - Should anything else happen now?

## Sign-off
- [ ] COBRA has listened (question 1), decided DEC-17 (question 2), and approves this gate. Signature / date:
