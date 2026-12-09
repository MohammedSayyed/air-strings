# Phase 5: Integration and feel (PRD + implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the working parts into an instrument: one-action start, self-healing sound, controls, measured latency, recorded takes, thresholds tuned to COBRA's hands (pinch, pluck **and poses**), and proof it survives a real session and plays every reel and metalstep move.
**Architecture:** adds an `EngineSupervisor` (pure state machine) plus a TD process launcher, `Config` overrides from `config/user.json`, a UI panel, a take recorder and a measurement protocol. No changes to the core interaction contracts.
**Tech stack:** TouchDesigner 2025, SuperCollider engine (Phase 1), `airstrings`, ffmpeg (for merging takes), pytest.
**Spec:** brief §2 (success), §11 items 2 and 5, Appendix B (`/as/hello`, `/as/ready`, resync), Appendix C (tunables).

## Global constraints
- Opening `td/AirStrings.toe` is the only action needed to play.
- Tuned values live in `config/user.json`, which `Config.load(path)` merges over the defaults. Defaults stay in code.
- Recording must not drop frames or audio: record from `out_null` in TD and from the main bus in SC.

## Review focus (this phase)
1. SC fails to start (wrong path, port in use) → the HUD says why in plain words and the instrument stays usable for visuals; no hang on exit.
2. The camera is unplugged mid-session → a HUD message, no crash, and it resumes when plugged back in. Any held expression resets (bend 0, growl off, wobble off).
3. Low light lowers tracking confidence → hands drop rather than jitter; no phantom strings, plucks or poses (thresholds on `score`).
4. Overrides in `user.json` with a typo or bad value → ignored with a HUD warning; defaults used.
5. Long session (15 min+) → no memory growth, no growing OSC log in RAM, and voices never leak in SC (stats voices back to 0 within 20 s of the last pluck).

---

## 1. Requirements
| ID | Requirement |
|---|---|
| P5-R01 | **Auto-start:** on project start TD sends `/as/hello` every 2 s. If there is no `/as/ready` within 1 s and no engine is running, it launches `sclang sc/engine/main.scd` (path from `Config.sclang_path` or env `SCLANG`) and shows the HUD state "starting sound…" → "sound ready" / "sound offline (reason)". On exit it terminates only the engine it launched. |
| P5-R02 | **Self-heal:** if `/as/ready` arrives again (restart), TD resyncs strings and expression (Phase 3). If the launched process dies, restart it once, then show offline. |
| P5-R03 | **Control panel** (`/project1/ui`, toggled with **H**). It contains: <br>• preset (`electric_B_per_string` default, `electric_A_one_amp`, `electric_C_brostep`), master, room mix; <br>• **tempo** (60–200, also `[` / `]`), with a beat light driven by `fx_state`; <br>• scale root (C…B) and scale (Hirajōshi 0-2-3-7-8 (default), major pentatonic 0-2-4-7-9, minor pentatonic 0-3-5-7-10, In 0-1-5-7-8, Ryūkyū 0-4-5-7-11); <br>• pitch reference offset (±12 st); <br>• poses on/off (off = no expression roles); <br>• overlay on/off, debug HUD on/off, clear all, record take. |
| P5-R04 | **Tuning panel** (debug HUD), with a "save" button that writes `config/user.json`. It has live sliders for: <br>• PINCH_ON/OFF, PINCH_INDEX_EXT_MIN, GRAB_RADIUS, CATCH_RADIUS, RELEASE_DISPLACEMENT, MIN_PLUCK_DISPLACEMENT, FORCE_SPEED_REF and ONE_EURO_*; <br>• the pose thresholds (OPEN_EXT_MIN, EXT_MIN, CURL_MAX, SPREAD_MIN_DEG, PALM_AREA_MIN, POSTURE_ENTER_S, POSTURE_STILL_SPEED, POSTURE_EXIT_S); <br>• the expression mappings (GROWL_Y_HIGH/LOW, WHAMMY_ST_PER_W, WHAMMY_DEADZONE_W, WOBBLE_Y_HIGH/LOW). <br>Live readouts show each hand's four extensions, spread and pose. |
| P5-R05 | **Takes:** **R** toggles a take. TD records `out_null` to `takes/<ts>.mov` at 60 fps; SC records the main bus to `takes/<ts>.wav`. A sync flash and click start each take. `tools/merge_take.py` aligns them by flash and click and muxes `takes/<ts>.mp4`. |
| P5-R06 | **Latency** (measured, documented in G5): <br>• tracking motion-to-photon ≤ 80 ms with a 60 fps camera (≤ 100 ms at 30 fps); <br>• sound onset within +20 ms of the visual snap (the engine's own share is ≤ 10 ms including the 4 ms limiter); <br>• total gesture → sound ≤ 100 ms (60 fps camera) or ≤ 120 ms (30 fps); <br>• **expression:** palm height → growl change and fist move → pitch change each ≤ 120 ms (60 fps camera); making a pose → growl audible ≤ 250 ms (this includes the 100 ms dwell). |
| P5-R07 | **Soak:** 15 minutes (5 min stress replay + 10 min live play including expression) with 0 audio dropouts (scsynth late messages 0, peak CPU < 70 %), < 1 % dropped TD frames, memory growth < 5 %, and SC voices back to 0 within 20 s of the last pluck. |
| P5-R08 | **Robustness checklist:** hands leave and enter; one hand only; a third person's hand; low light; camera unplug and replug; SC killed **while a whammy and a wobble are held**. Each behaves per the review focus above. |
| P5-R09 | **Performance mode:** **F** = fullscreen on the chosen monitor; UI and cursor hidden. |
| P5-R10 | **Reel checklist:** COBRA performs every move from REF-V01…V10 on demand, captured as a take. |
| P5-R11 | **Metalstep checklist:** COBRA performs each move on demand, captured as a take: <br>1. chugs on a low string (pluck + rest-mute) at about 150 BPM eighths; <br>2. a power chord (two strings, one sweep); <br>3. a dive bomb on a ringing chord and back; <br>4. a "yoi" growl sweep (palm low → high → low); <br>5. a wobble switched 1/4 → 1/8 → 1/8T while the other hand plucks; <br>6. a whammy dive while the other hand wobbles; <br>7. a tempo nudge with `]`. |

## 2. Files and interfaces
| File | Public names |
|---|---|
| `airstrings/config.py` | `Config.load(path) -> tuple[Config, list[str]]` (returns warnings); `Config.save_overrides(path, changed: dict)` |
| `airstrings/supervisor.py` | `EngineSupervisor(config)` with states `OFFLINE`, `PROBING`, `STARTING`, `READY`, `FAILED`; `.tick(t, ready_seen: bool, process_alive: bool \| None) -> list[str]` returns actions (`send_hello`, `launch`, `restart`, `resync`, `show:<text>`) |
| `airstrings/scales.py` | `SCALES = {"hirajoshi": (0,2,3,7,8), "major_pentatonic": (0,2,4,7,9), "minor_pentatonic": (0,3,5,7,10), "in": (0,1,5,7,8), "ryukyu": (0,4,5,7,11)}` |
| `tools/merge_take.py` | `find_flash(video) -> float`, `find_click(wav) -> float`, `merge(video, wav, out)` |
| `tools/latency_report.py` | reads a CSV of annotated slow-motion frame numbers and outputs the latency table |
| TD | `io/engine` (Execute DAT: onStart / onExit / frame tick → supervisor → `subprocess`), `ui` (panel), `hud` (Text TOP overlay), `rec` (Movie File Out TOP) |

## 3. Tasks

### Task 5.1: Config overrides
**Test:** `tests/test_config_overrides.py`:
- `test_load_merges_overrides`: {"catch_radius": 0.012, "open_ext_min": 0.9} gives those values with all others at defaults.
- `test_bad_keys_and_values_warn`: an unknown key or a wrong type gives a warning and the default is kept.
- `test_save_roundtrip`

Steps: FAIL → implement → PASS → commit `feat(core): config overrides`.

### Task 5.2: Engine supervisor and launcher
**Test:** `tests/test_supervisor.py`:
- `test_probe_then_ready`: hello is answered within 1 s, so READY with no launch.
- `test_launch_when_silent`: no reply in 1 s → `launch`, then READY after ready arrives.
- `test_restart_once_then_failed`: the process dies twice → one `restart`, then FAILED with "sound offline".
- `test_ready_again_triggers_resync`: the supervisor emits `resync` on every ready after the first.

Then wire `io/engine` in TD (subprocess, onExit terminate) and test by hand: kill sclang while a wobble is held, then confirm the HUD, the resync and that the wobble resumes. Commit `feat: engine supervisor and auto-start`.

### Task 5.3: Scales and control panel
**Test:** `tests/test_scales.py`:
- `test_all_scales_quantize_inside_scale`: for each scale and root, every `nearest()` result is in the scale.
- `test_root_shift`: root D shifts every note by +2.

Then build `ui` and `hud` in TD, wire them to `/as/preset`, `/as/tempo`, `/as/param` and the core config, and commit.

### Task 5.4: Takes
**Test:** `tests/test_merge_take.py`: synthetic video with a white flash at 1.234 s and a WAV with a click at 0.811 s → `merge` offset = 0.423 s ± 1 frame.

Then implement **R**, the SC `/as/record start|stop path` (promoted from the test API) and `tools/merge_take.py` (ffmpeg). Commit.

### Task 5.5: Latency measurement protocol
- [ ] **Tracking latency:** film the hand and the screen together with the iPhone at 240 fps; make 10 sharp hand moves; count the frames from the real motion to the skeleton moving on screen; median → table.
- [ ] **Audio vs visual snap:** in the same footage (phone mic), frames from the on-screen snap to the audio onset, over 10 plucks; median → table.
- [ ] **Expression:** in the same setup, 10 sharp fist drops on a ringing string (motion → audible pitch drop) and 10 palm raises during a growl (motion → audible vowel change); medians → table. Then 10 pose formations (hand starts opening → growl audible).
- [ ] **Engine path:** ping RTT/2 + hardware buffer (256 samples / 48 kHz = 5.3 ms) + limiter (4 ms) + one TD frame.
- [ ] `tools/latency_report.py` builds `docs/gates/G5/latency.md`. If over budget: switch the camera to 60 fps, lower the hardware buffer to 128, check the MediaPipe model setting, and only then consider POSTURE_ENTER_S. Commit.

### Task 5.6: Tuning session with COBRA
- [ ] Run the tuning panel live, replaying `session_02_postures.jsonl` first to start from measured margins.
- [ ] Adjust the thresholds until creating, grabbing, plucking and the three poses feel effortless and nothing fires by accident. Target: 0 accidental events, including role changes, in 2 minutes of free play.
- [ ] Save `config/user.json`, log the before/after values in the gate report, and commit.

### Task 5.7: Soak, robustness, checklists, sign-off
- [ ] Run the soak per P5-R07 and log metrics to `docs/gates/G5/soak.csv`.
- [ ] Walk the robustness checklist (P5-R08) and note the result of each item.
- [ ] Record the reel-moves take (P5-R10) and save a side-by-side with the reel.
- [ ] Record the metalstep take (P5-R11).
- [ ] Write `docs/gates/G5/GATE_REPORT.md` and get COBRA's sign-off.

## 4. Gate G5
| Check | Pass |
|---|---|
| `.venv/bin/pytest -q` | all green |
| One-action start | open the .toe → "sound ready" within 10 s, with no terminal needed |
| Self-heal | kill sclang → back to ready within 10 s; strings and the held expression sound again |
| Latency | meets P5-R06 (table in latency.md) |
| Soak | meets P5-R07 |
| Robustness | every P5-R08 item behaves as specified |
| Reel checklist | every move performed on demand; take saved |
| Metalstep checklist | every move performed on demand; take saved |
| Accidental events | 0 in 2 minutes of free play (from the tuning log) |
| Feel | COBRA: "plays like an instrument, and it growls" (signed) |

## 5. References
All REF-V images (reel checklist), [REF-D01](../refs/diagrams/REF-D01_architecture.png), [REF-D04](../refs/diagrams/REF-D04_osc_sequence.png), [REF-D10](../refs/diagrams/REF-D10_hand_postures.png), [REF-D11](../refs/diagrams/REF-D11_expression_mappings.png), `docs/refs/audio/reference_engine_electric_B.wav`.

## 6. Risks
| Risk | Mitigation |
|---|---|
| Camera only does 30 fps at 720p | Try 640×360 at 60 fps for tracking only (MediaPipe input), keeping the display at 720p from the same camera if the plugin allows; otherwise accept the 120 ms budget. |
| Takes drop frames on the laptop | Record with a lighter codec (H.264 hardware encode) or at 1080p30 for sharing. |
| Fatigue: two-hand pinch-and-hold, or holding a pose, is tiring | Tuning can lower PINCH_ON strictness. A pose only needs holding while its effect is wanted. A latched wobble (a toggle instead of a hold) is a possible later DEC, not v1. |
| COBRA's poses don't match the model's thresholds | Tune from `session_02` margins (Phase 2 CSV), not by feel alone. Record every change in `user.json` and the gate report. |

## 7. Definition of done
Gate G5 is green, COBRA has signed off, and `v1.0.0` is tagged.
