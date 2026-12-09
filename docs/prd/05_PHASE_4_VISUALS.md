# Phase 4: Visuals (PRD + implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The reel's look at a steady 60 fps, with light that moves with the sound. That means:
- the darkened mirrored webcam, hand skeleton with rings, white strings with end caps and a ruler, a dashed preview, a V-bend while caught, a lens-shaped coloured vibration with glow, and falling sparks;
- **plus** strings that sag on a whammy dive, halos that swell and pulse with the growl and wobble, and role rings on posed hands.
**Architecture:** the core's `RenderState` (string rows, bends, sag, vibrations, spark bursts, hands with roles, expression) → TD tables → a render network under `/project1/visuals` → composite → `out_window` + `out_null`. The engine's `/as/fx_state` (via `io/fx`) feeds the glow. The maths lives in `render_state.py` (tested); TD only draws.
**Tech stack:** TouchDesigner 2025 (SOP or POP geometry, Render TOP, Bloom TOP, Feedback TOP, Particle POP), `airstrings` + numpy, pytest.
**Spec:** brief §5 (B7–B10), Appendix A.5, Appendix C.6, [REF-D08](../refs/diagrams/REF-D08_vibration_model.png), [REF-D09](../refs/diagrams/REF-D09_string_geometry.png), [REF-D13](../refs/diagrams/REF-D13_expression_visuals_mock.png), all REF-V images.

## Global constraints
- Every size is in frame widths (Appendix C.6 gives px at 1280 wide). Nothing is hard-coded in TD: it reads `Config`.
- **The visual snap happens on the same frame the `StringPlucked` event is emitted** (the same frame OSC is sent).
- Visual vibration frequency is 8–14 Hz (DEC-11), not the audio pitch.
- **Expression drawing sources:**
  - The sag follows the core's `ExpressionState.bend_st` (what TD just sent, so no network delay).
  - The growl and wobble glow follow the engine's `/as/fx_state` `w_eff` and `depth` (what you hear, including the wobble LFO). If `fx_state` is older than FX_STATE_STALE_S (0.25 s), fall back to the core's `growl_depth` and `growl_w`.
- Expression never changes a string's hue (DEC-07): only sag, halo width and intensity.
- Performance target: ≥ 60 fps at 1280×720 on the M1 Pro with the stress fixture.

## Review focus (this phase)
1. 24 strings vibrating at once while wobbling (a big strum with horns up) → the frame rate holds and the glow doesn't wash out to white (bloom clamped, halo gain capped at 1 + GROWL_GLOW_GAIN).
2. Very short strings (L ≈ 0.05) → the ruler, caps and rings stay legible and don't overlap into a blob; scale tick heights down below L = 0.1. The sag scales with L, so short strings barely sag.
3. A string dragged, or diving, while vibrating → the vibration rides on the sagged, moving geometry; no stretching artefacts.
4. Sparks near the frame edge → they leave the frame cleanly; no wrap-around.
5. Mute while vibrating (a finger rests on it) → the vibration dies within 0.15 s, like the sound.

---

## 1. Requirements
| ID | Requirement | Reference |
|---|---|---|
| P4-R01 | Background: mirrored webcam, brightness −15 %, saturation −20 %. Black while the Camera switch is off (MediaPipe's `video` output freezes on its last frame). | REF-V07 |
| P4-R02 | Hand overlay: bones 3 px BONE_COLOR, joints r = 4 px JOINT_COLOR, rings r = 9 px stroke 2 px on thumb and index tips, white when idle and orange while pinching. | REF-V08 |
| P4-R03 | Resting string: core 2.5 px white; endpoint rings r = 6 px; end caps perpendicular from −0.012 W to the ruler; ruler at +RULER_OFFSET along n with 12 divisions (13 ticks) alternating long and short; a faint tint of the last glow colour (10 %). | REF-V02 |
| P4-R04 | Preview: dashed white line (10 px on, 8 px off) between the pinch points, with rings at the ends; red flash when `refused`. | REF-V01 |
| P4-R05 | Caught: the string is drawn A → finger point → B; the ruler and caps stay on the rest line. | REF-V03 (panel 2) |
| P4-R06 | Vibration: on pluck, the string is displaced along n by `Vibration.displacement(s, t)`: 6 modes, triangle start at s0 = pos, f_vis(L), τ(L). **A0** = the pull δ at release for snap and slide-off plucks, and force × RELEASE_DISPLACEMENT for fast crosses. The initial displacement points toward the pull side. After a mute, τ drops to 0.05 s. A new pluck on a vibrating string replaces its vibration. | REF-D08, REF-V03 (panel 4) |
| P4-R07 | Glow and lens: a coloured halo (palette colour per pluck, DEC-07) with intensity exp(−t / (1.3τ)), rendered through Bloom; a lens look from a Feedback TOP (per-frame decay 0.80, tunable) on the vibrating-halo layer only. | REF-V05, REF-V09 |
| P4-R08 | Sparks: a burst per pluck at (x, y). Count 20 + 40·force. Speed 0.25–0.8 W/s in a 140° cone around −pull_dir with an upward bias. Gravity 1.4 W/s² down, drag 1.2 s⁻¹, life 0.35–0.9 s. Drawn as streaks of length ≈ speed × 0.03 s, white → #FFF6C8, additive, fading over life. Built with Particle POP; Particle SOP or GLSL is the fallback. | REF-V06 |
| P4-R09 | Composite order: background → hands → strings (core, ruler, caps, rings) → glow (add) → sparks (add) → UI. Output to `out_window` (fullscreen toggle) and `out_null` (recording). | REF-D01 |
| P4-R10 | Performance: ≥ 60 fps at 1280×720 with `stress_24.jsonl` (wobble held during the strums); GPU frame time < 8 ms; `render_state` build < 1 ms per frame (Python). | — |
| P4-R11 | **Whammy sag:** every string's drawn polyline is offset by sag(s) = WHAMMY_SAG_PER_ST × \|bend_st\| × L × sin(πs). The offset follows the screen-down normal (n with n_y ≥ 0; +x if the string is vertical) for a dive, and the opposite for a pull-up. Vibration and caught bends are added on top; the ruler and caps stay on the rest line. | REF-D13 panel 2 |
| P4-R12 | **Growl and wub glow:** while a string's halo is visible, its width is × (1 + GROWL_HALO_WIDTH_GAIN × depth) and its intensity × (1 + GROWL_GLOW_GAIN × depth × w_eff), using `fx_state` with the staleness fallback. The glow therefore pulses with the wobble at the engine's rate. | REF-D13 panels 3–4 |
| P4-R13 | **Role rings:** a hand in GROWL, WHAMMY or WOBBLE gets a palm ring (ROLE_RING_RADIUS, ROLE_RING_WIDTH) in its ROLE_COLOR; HOLD is grey. While wobbling, the ring scales to BEAT_PULSE_SCALE on each beat (a drop in `fx_state.beat`) and decays back over BEAT_PULSE_DECAY. | REF-D13, REF-D10 |

## 2. Files and interfaces
| File | Public names |
|---|---|
| `render_state.py` (part 2) | `Vibration(t0, a0, s0, f_vis, tau, color_index, normal_sign)` with `.displacement(s: np.ndarray, t) -> np.ndarray`, `.envelope(t) -> float`, `.mute(t)` <br> `string_polyline(row, vibration, t, bend_st=0.0, n=64) -> np.ndarray`: n × 2 points, already resting, bent, sagged or vibrating; TD only draws it <br> `sag_offset(a, b, s: np.ndarray, bend_st, config) -> np.ndarray` (n × 2) <br> `halo_gain(depth, w_eff, config) -> tuple[float, float]`: (width multiplier, intensity multiplier) <br> `glow_source(fx_state, fx_age_s, expression, config) -> tuple[float, float]`: (depth, w_eff) with the staleness fallback <br> `beat_pulse(t_since_beat, config) -> float`: ring scale <br> `vis_params(length, config) -> (f_vis, tau)`; `palette_color(index, config) -> tuple[float, float, float]`; `ruler_ticks(a, b, config) -> np.ndarray` (13 × 2 × 2 segments); `end_caps(a, b, config)` <br> `SparkBurst(x, y, count, dir, cone_deg, speed_range, life_range, t0)` <br> `RenderState` gains `vibrations`, `bursts`, `flash` |
| `tests/fixtures/stress_24.py` | builds `stress_24.jsonl`: 24 strings are drawn, then a strum across all of them every 0.5 s for 60 s, with the other hand in HORNS for the second half |
| TD `/project1/visuals` | `bg`, `cam_ortho` (x ∈ [0, 1], y ∈ [0, FRAME_ASPECT], y down), `hands_geo` (incl. role rings), `strings_geo` (core, halo, ruler, caps, rings), `preview_geo`, `render_strings`, `render_halo`, `bloom`, `lens_feedback`, `sparks` (Particle POP fed from the `plucks` table), `comp`, `out_null`. The halo width and intensity come from `halo_gain` evaluated each frame with `glow_source(io/fx, …)`. |

## 3. Tasks

### Task 4.1: Vibration and visual parameters
**Test:** `tests/test_vibration.py`:
- `test_vibration_starts_at_triangle_shape`: s0 = 0.3, A0 = 0.03; at t = 0 the max |displacement − A0·triangle| ≤ 0.12·A0.
- `test_vibration_zero_at_ends`: s = 0 and s = 1 give 0 at all t.
- `test_vibration_decays_with_tau`: envelope(τ) / envelope(0) = e⁻¹ ± 5 %.
- `test_mute_kills_vibration_fast`: after `.mute(t1)`, envelope(t1 + 0.15) < 0.06·envelope(t1) (e⁻³ ≈ 0.050).
- `test_vis_params_depend_on_length`: L = 0.05 gives f ≈ 13.5 Hz and τ ≈ 0.49 s; L ≥ 0.6 gives 8 Hz and 0.9 s.
- `test_palette_cycles_per_pluck`: three plucks give colour indices 0, 1, 2, then 0 again.

Steps: FAIL → implement → PASS → commit `feat(core): vibration model and visual params`.

### Task 4.2: Geometry helpers for drawing
**Test:** `tests/test_draw_geometry.py`:
- `test_ruler_ticks_scale_with_length`: tick k sits at A + k/12·(B − A) + RULER_OFFSET·n (± 1e-9); heights alternate long and short.
- `test_short_string_ticks_shrink`: L = 0.05 scales tick heights by L / 0.1.
- `test_end_caps_perpendicular`: the cap direction · u = 0.
- `test_bend_polyline_when_caught`: the string row's polyline is [A, F, B].
- `test_spark_burst_params_scale_with_force`: force 0.25 gives a count of 30; force 1.0 gives 60; dir = −pull_dir.
- `test_render_state_24_strings_under_1ms`

Steps: FAIL → implement → PASS → commit `feat(core): drawing geometry and spark bursts`.

### Task 4.3: Expression drawing maths
**Test:** `tests/test_expression_visuals.py`:
- `test_sag_shape_and_direction`: A = (0.2, 0.3), B = (0.6, 0.3) (L = 0.4), bend −10 → the midpoint moves +y by 0.004 × 10 × 0.4 = 0.016 (± 1e-9); bend +2 → −y by 0.0032; bend 0 → no offset.
- `test_sag_zero_at_ends`: s = 0 and 1 have zero offset for any bend.
- `test_sag_vertical_string_goes_sideways`: A = (0.5, 0.1), B = (0.5, 0.5) → the offset is along +x.
- `test_polyline_adds_vibration_to_sag`: `string_polyline` with a vibration and bend −6 = rest + sag + vibration along n (± 1e-9).
- `test_halo_gain_formula`: depth 0 → (1, 1); depth 1, w_eff 0.5 → (1.8, 1.5); depth 1, w_eff 1 → (1.8, 2.0) and never above.
- `test_fx_state_staleness_fallback`: fx_age 0.1 s → uses fx_state; 0.3 s → uses the core's (growl_depth, growl_w).
- `test_beat_pulse_decay`: t = 0 → 1.3; t = 0.15 → 1.0 (± 0.01); t > 0.15 → 1.0.

Steps: FAIL → implement → PASS → commit `feat(core): sag, wub glow and beat pulse maths`.

### Task 4.4: TD render network (via MCP)
- [ ] Build `/project1/visuals` per §2. Geometry comes from the tables: a Script SOP rebuilding the polylines each frame is acceptable if the fps target holds; otherwise move to POPs or instancing.
- [ ] Use an orthographic camera so 1 unit = frame width. Check by drawing a test cross at (0.5, 0.28) and confirming it sits at the frame centre.
- [ ] Glow: `render_halo` → Bloom TOP (clamp the output, so no white-out at 24 strings). Lens: Feedback TOP on the halo layer only. Halo width and intensity per frame from `halo_gain(glow_source(...))`.
- [ ] Role rings in `hands_geo`, with the beat pulse driven by drops in `io/fx` `beat`.
- [ ] Sparks: Particle POP births from `plucks` rows; gravity, drag, life and streak rendering per P4-R08.
- [ ] No cook errors. Save.
- [ ] Commit `feat(td): render network with expression visuals`.

### Task 4.5: Reference match and performance
- [ ] Replay `tests/fixtures/live/session_01.jsonl`, `session_02_postures.jsonl` and both scenarios.
  - For each REF-V01…V10, save a side-by-side screenshot (ours | reference) to `docs/gates/G4/compare/REF-Vxx.png`.
  - Do the same for REF-D13's four panels (`compare/REF-D13_n.png`).
  - Fill the checklist in §4.
- [ ] **Wub sync:** with the engine running, hold a wobble at 1/8 and film the screen with sound (or capture `out_null` plus the SC take). In 4 s of footage, halo brightness peaks line up with the growl's vowel peaks within 1 frame. Log the frame pairs to `docs/gates/G4/wub_sync.csv`.
- [ ] Replay `stress_24.jsonl`. Log fps and GPU time from the Perform CHOP to `docs/gates/G4/perf.csv`: ≥ 60 fps, GPU < 8 ms.
- [ ] Tune Feedback decay, Bloom, halo width and the expression gains by eye with COBRA, then record the final values in `Config`.
- [ ] Commit `test(visuals): reference comparisons, wub sync and perf`.

## 4. Gate G4
| Check | Pass |
|---|---|
| `.venv/bin/pytest -q` | all green |
| REF-V01 create | dashed preview with rings; solid string with caps and ruler on release |
| REF-V02 anatomy | core, rings, caps, ruler and 12 divisions; proportions match within about 20 % |
| REF-V03 pluck | V-bend while caught; snap → glow + sparks; vibration fades in 1–2 s |
| REF-V04 re-tune | ruler and caps follow the dragged end; orange pinch rings |
| REF-V05 vibration | white core + coloured halo + lens envelope |
| REF-V06 sparks | streaks spray from the release point and fall; life < 1 s |
| REF-V07 web | 12+ strings legible; resting tint |
| REF-V08 hands | colours and sizes as specified |
| REF-V09 palette | magenta, cyan and yellow-green cycling per pluck |
| REF-V10 strum | every crossed string glows and sparks at its own crossing |
| REF-D13 whammy | every string sags smoothly on a dive (more on long strings) and springs back with the sound |
| REF-D13 growl/wobble | halos widen with the growl; the glow wubs in sync (wub_sync.csv within 1 frame); hues unchanged |
| Role rings | cyan, red and magenta palm rings on GROWL, WHAMMY and WOBBLE; grey on HOLD; the horns ring kicks on the beat |
| Sync | in the screen recording, the snap frame and the pluck OSC send are the same frame (log both frame numbers) |
| Performance | ≥ 60 fps at 1280×720 with stress_24 (wobbling half); GPU < 8 ms |
| Sign-off | COBRA: "looks like the reel or better, and the light moves with the wub" |

## 5. References
All REF-V images, [REF-D08](../refs/diagrams/REF-D08_vibration_model.png), [REF-D09](../refs/diagrams/REF-D09_string_geometry.png), [REF-D13](../refs/diagrams/REF-D13_expression_visuals_mock.png) (generated mock: a starting point, not a pixel target), [REF-D10](../refs/diagrams/REF-D10_hand_postures.png).

## 6. Risks
| Risk | Mitigation |
|---|---|
| Script SOP too slow at 24 × 64 points | Move string geometry to POPs, or instance segments with the displacement computed in a GLSL vertex shader from per-string uniforms (sag included). |
| Feedback lens smears the moving hands | Apply feedback to the halo layer only, never to the composite. |
| Bloom differs between the Mac and RTX GPUs | Tune on the Mac (primary); check on Windows. |
| `fx_state` arrives late or jittery, so the glow stutters | Interpolate w_eff at the TD frame time from the last two messages; fall back to the core's values when stale (P4-R12). |
| The wub glow reads as flicker rather than rhythm | Tune GROWL_GLOW_GAIN down, or apply it to the halo width only; COBRA decides in G4. |

## 7. Definition of done
Gate G4 is green, the comparisons, wub-sync and perf logs are committed, and COBRA has signed off.
