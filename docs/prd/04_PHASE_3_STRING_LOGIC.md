# Phase 3: String logic, interaction and expression (PRD + implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Everything you can *do* with the strings, as a deterministic, unit-tested core that emits events and drives the SC engine over OSC:
- create, grab and re-tune, delete, catch/bend/snap pluck, fast-cross pluck, strum, clear;
- the expression hands: growl, whammy and wobble, plus the tempo keys.
**Architecture:** `InteractionEngine.update(hands: list[HandState], t) -> FrameResult(events, render_state)`, called once per TD frame after Phase 2's `HandInput`. It assigns per-hand roles, runs the string and pluck logic for FREE and pinching hands, and hands posed hands to `ExpressionEngine`. Events → `events_to_osc` → OSC Out DAT. The render_state tables feed Phase 4.
**Tech stack:** `airstrings` (stdlib + numpy), pytest, python-osc (tools only), TD via MCP for wiring.
**Spec:** brief §5–§7, [REF-D02](../refs/diagrams/REF-D02_interaction_modes.png), [REF-D12](../refs/diagrams/REF-D12_hand_roles.png), [REF-D03](../refs/diagrams/REF-D03_pluck_state_machine.png), [REF-D09](../refs/diagrams/REF-D09_string_geometry.png), [REF-D05](../refs/diagrams/REF-D05_pitch_rule.png), [REF-D11](../refs/diagrams/REF-D11_expression_mappings.png), Appendix B (B.3 mapping), Appendix C.2–C.4 and C.7.

## Global constraints
- Pure and deterministic: no clock reads, no randomness, no TD imports. The same hand sequence always gives the same events.
- Units are frame widths. Endpoints are clamped to [0, 1] × [0, FRAME_ASPECT].
- Ids are monotonic ints starting at 1 and are never reused.
- Never divide by zero: zero-length segments return s = 0 and d = distance to A.
- Expression values are **absolute** and position-based (never integrated from velocity), so a dropped frame or a dt spike can't make them drift.

## Review focus (this phase)
Brief §11 items 1–5 are owned here; their tests are named in Tasks 3.3–3.6. Also local to this phase:
- **Dragging an endpoint off-frame, or collapsing a string.** Expect: endpoints clamp to the frame; notes clamp to E♭2…A♭6; a release below L_MIN deletes; no NaN from zero length. Tests: `test_drag_outside_frame_clamps`, `test_zero_length_never_nan`, `test_release_below_lmin_deletes`.

---

## 1. Normative behaviour

### 1.1 Per-hand roles (the precise form of REF-D02 and REF-D12)
Each tracked hand has a role every frame:
- **FREE:** not pinching, no pose. Its index tip is a **plucker**.
- **PINCH_FREE:** pinching, not holding anything.
- **GRAB(string_id, end):** pinching and holding endpoint `end` ∈ {A, B} of a string.
- **GROWL / WHAMMY / WOBBLE:** holding the OPEN / FIST / HORNS pose. Never plucks, never pinches.
- **HOLD:** holding a pose whose role the other hand already has. Does nothing; never plucks.

Transitions:
- **Pinch on edge** (only while FREE): if the nearest endpoint within GRAB_RADIUS is not already grabbed, the role becomes GRAB; otherwise PINCH_FREE.
- **Pinch off edge** (or the hand's track is dropped): back to FREE.
- **Pose enter edge** (only while FREE): OPEN → GROWL, FIST → WHAMMY, HORNS → WOBBLE, or HOLD if the other hand holds that role.
- **Pose exit edge** (or the track is dropped): back to FREE, and `PluckEngine.cooldown_hand(hand, t)` puts every pluck machine of that hand into COOLDOWN.
- Pose edges are ignored while PINCH_FREE or GRAB; pinch edges are ignored while posed. While a hand is stale (Phase 2), its role is frozen.

Every role change emits `RoleChanged(hand_id, role)` (visual only).

**Preview** exists exactly when both hands are PINCH_FREE. Its endpoints are the two pinch points, and it emits `PreviewChanged(a, b, length, note, refused)` every frame. `refused` is true at MAX_STRINGS. When either hand leaves PINCH_FREE:
- If L ≥ L_MIN and the preview is not refused: emit `StringCreated` and `PreviewCleared`.
- If refused: emit `CreateRefused` and `PreviewCleared`.
- Otherwise: emit `PreviewCleared` only.

If the other hand was **dropped** (not just stale), the preview is cancelled.

**Grab:** each frame, the endpoint moves to the hand's pinch point (clamped). Recompute L, `midi_cont = length_to_midi(L)` and `note = quantizer.step(prev_note, midi_cont)`. Emit `StringMoved(id, a, b, pan_mid)` each frame and `StringRetuned(id, note)` when the note changes. On release with L < L_MIN, emit `StringDeleted(id)`. Two hands may grab two different endpoints, including both ends of one string.

**Keys:** `c` → `AllCleared` (removes all strings); `z` → `StringDeleted(newest id)`; `[` / `]` → `TempoChanged` (tempo − / + TEMPO_STEP, clamped to TEMPO_MIN…TEMPO_MAX; no event at a limit).

### 1.2 Pluck machine (the precise form of REF-D03), one per (string, plucker hand)
Pluckers are the index tips of **FREE** hands only. Each frame: (s, d) = `project(p, a, b)` for the fingertip p on the current geometry. Let d_prev be the previous frame's d for this machine, dt_eff = max(t − t_prev, DT_MIN) with DT_MIN = 1/120 s, and v⊥ = |d − d_prev| / dt_eff.
- **FREE → CAUGHT:** when |d| < CATCH_RADIUS and S_MARGIN < s < 1 − S_MARGIN. Set `entry = sign(d_prev)` (+1 if zero) and emit `StringMuted(id, MUTE_RELEASE)`.
- **While CAUGHT:** pull δ = max(0, −entry · d) (displacement through to the far side). The render state shows the string bent A → p → B.
  - δ ≥ RELEASE_DISPLACEMENT → **snap**: emit `StringPlucked(id, pos=s, force, pan, x, y, pull_dir)` and go to COOLDOWN.
  - s leaves (0, 1) with δ ≥ MIN_PLUCK_DISPLACEMENT → **slide-off pluck**, same event.
  - s leaves (0, 1) with δ < MIN_PLUCK_DISPLACEMENT → FREE, no pluck.
  - The finger goes back past the catch band on the entry side (entry · d > CATCH_RADIUS) → FREE, **no pluck** (a rest-mute only: this is how chugs are played).
  - The plucker starts pinching, takes a pose, is dropped, or the string is deleted → FREE, no pluck.
- **FREE → fast cross:** `crossing(p_prev, p, a, b)` returns s_c ∈ (S_MARGIN, 1 − S_MARGIN) and the machine was not caught. Emit `StringPlucked(pos=s_c, force=clamp(min(v⊥/FORCE_SPEED_REF, 1)^0.8, 0.08, 1))` and go to COOLDOWN. This uses segment intersection, so it works with any dt.
- **COOLDOWN → FREE:** once t − t_pluck ≥ PLUCK_DEBOUNCE_MS and |d| > CATCH_RADIUS. `cooldown_hand` sets t_pluck = t for every machine of the hand.
- **Snap or slide-off force:** `clamp(0.65·δ/RELEASE_DISPLACEMENT + 0.35·min(v⊥/FORCE_SPEED_REF, 1), 0.05, 1)`. pull_dir is the unit vector from the rest line to the fingertip at release; Phase 4 sprays sparks opposite to it.
- **pan** = clamp((x − 0.5)·2·PAN_WIDTH, −1, 1), using the fingertip x at release (or the crossing point).
- **Ordering:** plucks from several fast crosses in one frame are emitted in order of the crossing fraction along p_prev → p, so a strum comes out in the order it was swept.
- **Colour:** `InteractionEngine` keeps a `pluck_counter`. On every `StringPlucked` it sets the string's `color_index = pluck_counter % len(PALETTE)`, then increments the counter (DEC-07).

### 1.3 Pitch
`midi_cont = PITCH_REF_MIDI_AT_FULL_WIDTH + 12·log2(1 / max(L, 1e-6))`. `ScaleQuantizer.nearest` returns the nearest note in SCALE_STEPS (rooted at SCALE_ROOT), clamped to MIDI_MIN…MIDI_MAX. `step(prev, m)` keeps `prev` unless `m` is more than NOTE_HYSTERESIS_ST beyond the midpoint between `prev` and its neighbour in that direction. It may step several notes in one frame if `m` jumped.

### 1.4 Expression (`expression.py`, [REF-D11](../refs/diagrams/REF-D11_expression_mappings.png))
`ExpressionEngine.update(posed, t)` receives the hand holding each role (`posed[Role.GROWL]`, `posed[Role.WHAMMY]` and `posed[Role.WOBBLE]`, each a `HandState` or None) and keeps `ExpressionState(growl_depth, growl_w, bend_st, wobble_on, wobble_div, tempo_bpm)`. Let y be that hand's `palm[1]`.
- **Growl:** while a GROWL hand exists, `growl_w = clamp((GROWL_Y_LOW − y) / (GROWL_Y_LOW − GROWL_Y_HIGH), 0, 1)`. `growl_depth = 1` while a GROWL **or** WOBBLE hand exists, else 0. `growl_w` keeps its last value when the hand leaves.
- **Whammy:**
  - On the WHAMMY hand's first frame, `anchor = y`. Then Δy = y − anchor and `bend_st = 0` if |Δy| ≤ WHAMMY_DEADZONE_W, else `−WHAMMY_ST_PER_W · (Δy − sign(Δy)·WHAMMY_DEADZONE_W)`, clamped to WHAMMY_MIN_ST…WHAMMY_MAX_ST.
  - When the role ends, `bend_st = 0`. A stale hand freezes it; a dropped hand ends the role.
- **Wobble:** while a WOBBLE hand exists, `wobble_on = True` and `wobble_div` comes from four equal zones between WOBBLE_Y_HIGH and WOBBLE_Y_LOW: top zone (and above) → 4, then 3, 2, bottom zone (and below) → 1. The zone only changes once y is past a boundary by WOBBLE_ZONE_HYST_W. When the role ends, `wobble_on = False` and `wobble_div` keeps its value.
- **Events:** `GrowlChanged(depth, w)` when depth or w moved by ≥ EXPR_SEND_EPS_W since the last sent value. `BendChanged(st)` when it moved by ≥ EXPR_SEND_EPS_ST, and always when it returns to exactly 0. `WobbleChanged(on, div)` and `TempoChanged(bpm)` on any change. At most one of each per frame, emitted after the string and pluck events of that frame.
- **Resync:** `resync_events()` returns `TempoChanged, WobbleChanged, GrowlChanged, BendChanged` with the current values (always, even if they are defaults).

### 1.5 Events → OSC
Appendix B.3 exactly. Messages from one frame are sent in event order, in one OSC bundle stamped with the frame's send time + `OSC_LATENCY_MS` (DEC-23, protocol v2). TD's OSC Out DAT may not let you set a time tag. If it can't, `osc_protocol.py` encodes the bundle itself (stdlib `struct`, NTP time tag), and `td_adapter` sends the bytes over UDP to 127.0.0.1:57120. `tools/osc_phrase.py` (Phase 1) sends the same way. Pan for a pluck goes just before the pluck when it differs from the last pan sent for that id by more than PAN_SEND_EPS. `InteractionEngine.resync_events()` = `StringCreated` for every string, then `ExpressionEngine.resync_events()`.

## 2. Files and interfaces
| File | Public names (exact) |
|---|---|
| `geometry.py` | `SegFrame(u, n, length)`, `seg_frame(a, b)`, `project(p, a, b) -> (s, d)` (d > 0 on the +n side), `crossing(p0, p1, a, b) -> float \| None`, `crossing_fraction(p0, p1, a, b) -> float \| None` (position along p0 → p1) |
| `pitch.py` | `length_to_midi(length, ref)`, `ScaleQuantizer(steps, root, midi_min, midi_max, hysteresis_st)` with `.nearest(m)` and `.step(prev, m)` |
| `strings.py` | `AirString` (mutable: `id, a, b, note, midi_cont, color_index, created_t, last_pan_sent`), `StringField(max_strings)` with `.add(a, b, note, midi_cont, t) -> AirString \| None`, `.remove(id)`, `.get(id)`, `.all()`, `.newest()`, `.nearest_endpoint(p, radius, exclude) -> tuple[int, str] \| None` |
| `events.py` | frozen dataclasses: `StringCreated(id, a, b, note, pan, length)`, `StringMoved(id, a, b, pan)`, `StringRetuned(id, note)`, `StringDeleted(id)`, `AllCleared()`, `StringMuted(id, release)`, `StringPlucked(id, pos, force, pan, x, y, pull_dir)`, `PreviewChanged(a, b, length, note, refused)`, `PreviewCleared()`, `CreateRefused()`, `RoleChanged(hand_id, role)`, `GrowlChanged(depth, w)`, `BendChanged(st)`, `WobbleChanged(on, div)`, `TempoChanged(bpm)` |
| `plucking.py` | `PluckMachine` (state enum FREE / CAUGHT / COOLDOWN), `PluckEngine(config)` with `.update(strings, pluckers: dict[int, tuple[float, float]], t) -> list`, `.caught() -> dict[int, tuple[int, tuple]]` (string id → (hand id, finger point)), `.cooldown_hand(hand_id: int, t: float) -> None` |
| `expression.py` | `ExpressionState` (frozen: `growl_depth, growl_w, bend_st, wobble_on, wobble_div, tempo_bpm`), `ExpressionEngine(config)` with `.update(posed: dict[Role, HandState \| None], t) -> tuple[ExpressionState, list]`, `.handle_key(key: str) -> list`, `.resync_events() -> list`, `.state` |
| `interaction.py` | `Role` (enum FREE, PINCH_FREE, GRAB, GROWL, WHAMMY, WOBBLE, HOLD), `FrameResult(events, render_state)`, `InteractionEngine(config)` with `.update(hands, t) -> FrameResult`, `.handle_key(key: str) -> list`, `.resync_events() -> list`, `.roles() -> dict[int, Role]` |
| `osc_protocol.py` | `PROTOCOL_VERSION = 2`, `events_to_osc(events, strings_state) -> list[tuple[str, list]]` |
| `render_state.py` (part 1) | `StringRow(id, a, b, note, color_index, caught_point \| None, grabbed: bool)`, `PreviewRow(a, b, note, refused)`, `HandRow(id, role, palm, index_tip, thumb_tip, pinch_active)`, `RenderState(strings, preview, plucks, hands, expression)` (`plucks` = this frame's `StringPlucked` events; `expression` = the current `ExpressionState`) |
| `tools/osc_tee.py` | listens on 57121, logs JSONL to `out/osc_log.jsonl`, forwards to 57120 |
| `tests/fixtures/scenario_reel.py` | `build() -> list[tuple[float, list[RawHand]]]` scripted per Task 3.7 |
| `tests/fixtures/scenario_metal.py` | `build() -> list[tuple[float, list[RawHand]]]` scripted per Task 3.7 (uses `handgen.posed_hand`) |

TD wiring (`/project1/core`):
- `engine` (Execute DAT, onFrameStart, after `input/adapter`) runs `InteractionEngine.update`, then `osc_protocol.events_to_osc`, then `io/osc_out` (in order), and writes the tables `strings`, `preview`, `plucks`, `hands_roles` and `expression` (Table DATs).
- `keys` (Keyboard In DAT) calls `handle_key` for `c`, `z`, `[`, `]`.
- `io/osc_in` callback: on `/as/ready`, send `resync_events()`.
- `io/fx` (OSC In CHOP on 7401, channels `w_eff, depth, bend, beat` from `/as/fx_state`) is used by Phase 4.
- `io` gets a `Monitor` toggle that sends to 57121 (the tee) instead of 57120.

## 3. Tasks

### Task 3.1: Geometry
**Test:** `tests/test_geometry.py`:
- `test_project_s_and_d`: a=(0.2, 0.3), b=(0.6, 0.3), p=(0.3, 0.32) gives s=0.25 and d=+0.02 when n points to +y.
- `test_crossing_inside_segment`: p0=(0.4, 0.2), p1=(0.4, 0.4) crosses at s=0.5.
- `test_crossing_outside_segment_none`: p0=(0.7, 0.2), p1=(0.7, 0.4) gives None.
- `test_zero_length_never_nan`: a == b gives finite s and d; crossing gives None.

Steps: FAIL → implement → PASS → commit `feat(core): string geometry`.

### Task 3.2: Pitch and quantiser
**Test:** `tests/test_pitch.py`:
- `test_length_to_midi_matches_reel_table`: for (L, note) in Appendix A.3 **excluding** the three boundary rows (14.35, 15.20, 17.65 s), `nearest(length_to_midi(L, 38.97)) == note`.
- `test_full_width_is_eflat2`: L = 1.0 gives 39.
- `test_quantizer_hysteresis_no_flicker`: m oscillates 61.0 ± 0.15 around the C4/D4 midpoint, so `step` never changes the note.
- `test_quantizer_multi_step_jump`: prev 62, m 75.2 gives 75.
- `test_clamp_range`: L = 0.01 gives 92; L = 3.0 gives 39.

Steps: FAIL → implement → PASS → commit `feat(core): pitch rule and scale quantiser`.

### Task 3.3: Create, grab, re-tune, delete
**Files:** `strings.py`, `events.py`, `interaction.py` (roles FREE/PINCH_FREE/GRAB, preview, grab), `render_state.py` (part 1). **Test:** `tests/test_interaction_create_grab.py` (synthetic hands from `tests/fixtures/handgen.py`):
- `test_two_hand_pinch_creates_preview`: both hands pinch-on → `PreviewChanged` each frame; no `StringCreated` yet.
- `test_release_commits_string_silently`: release one pinch with L = 0.27 → `StringCreated(id=1, note=62)` and `PreviewCleared`; no `StringPlucked` or `StringMuted`.
- `test_short_release_cancels`: L = 0.03 → `PreviewCleared` only.
- `test_pinch_near_endpoint_grabs_not_creates`: pinch-on 0.02 W from endpoint B → role GRAB; no preview even if the other hand pinches.
- `test_drag_retunes_in_steps`: string A=(0.30, 0.25), B=(0.57, 0.25) (D4); drag B in 1 px steps to L = 0.075 → `StringRetuned` notes **exactly** `[63, 67, 68, 72, 74, 75, 79, 80, 84]`; drag back to L = 0.27 → `[80, 79, 75, 74, 72, 68, 67, 63, 62]`.
- `test_drag_outside_frame_clamps`: dragging to x = 1.3 keeps B.x = 1.0.
- `test_release_below_lmin_deletes`: drag B onto A and release → `StringDeleted(1)`.
- `test_hand_dropout_during_grab_keeps_endpoint`: the grabbing hand goes stale for 100 ms → endpoint unchanged, no delete or release events; it reappears and dragging continues.
- `test_dropout_during_preview_cancels_cleanly`: one hand is dropped (> HAND_LOST_MS) during preview → `PreviewCleared` only, and the next two-hand pinch works.
- `test_max_strings_refuses`: 24 strings exist, then a new preview has `refused=True`, and release gives `CreateRefused`.
- `test_keys_clear_and_undo`: `handle_key('z')` deletes the newest; `handle_key('c')` gives `AllCleared` and an empty field.

Steps: FAIL → implement → PASS → commit `feat(core): create/grab/retune/delete interaction`.

### Task 3.4: Pluck machine
**Files:** `plucking.py`; integrate into `interaction.py`. **Test:** `tests/test_plucking.py`:
- `test_catch_mutes_then_snap_plucks`: finger approaches from below at 0.5 W/s, catches (gives `StringMuted`), pushes through to δ = 0.03, then gives exactly one `StringPlucked`, with pos ≈ s ± 0.01 and force ≥ 0.65.
- `test_back_off_without_pull_no_pluck`: catch, then retreat to the entry side → `StringMuted` only (the chug's rest-mute).
- `test_slide_off_end_soft_pluck`: catch, pull δ = 0.01, slide past s = 1 → one pluck with force in [0.2, 0.45].
- `test_force_monotonic_with_pull`: slide-off plucks at δ = 0.008, 0.015, 0.025 have strictly increasing force.
- `test_fast_cross_plucks_once`: fingertip jumps 0.06 W across in one frame (dt 1/60) → one pluck; force from speed; no mute.
- `test_fast_cross_detected_with_large_dt`: same jump with dt = 0.15 → one pluck.
- `test_speed_clamped_on_dt_spike`: duplicate timestamp (dt = 0) → force finite and ≤ 1.
- `test_debounce_blocks_double_fire`: back-and-forth within 40 ms → one pluck.
- `test_pinching_hand_does_not_pluck`: a pinching hand's index tip crosses a string → no events.
- `test_finger_starting_pinch_while_caught_releases_without_pluck`
- `test_two_crossing_strings_independent`: X-shaped pair, finger sweeps through the intersection → exactly one pluck per string; no extra mutes.
- `test_strum_order_matches_crossing_order`: 5 parallel strings crossed in one frame → plucks ordered by crossing fraction.
- `test_cooldown_hand`: `cooldown_hand(1, t)` with the fingertip inside a catch band → no `StringMuted` until the fingertip leaves the band and PLUCK_DEBOUNCE_MS has passed.
- `test_same_input_same_events`: replaying a 300-frame synthetic sequence twice gives identical event lists.

Steps: FAIL → implement → PASS → commit `feat(core): pluck state machine`.

### Task 3.5: Expression roles and mapping
**Files:** `expression.py`; extend `interaction.py` (poses → roles, HOLD, cooldown on exit, keys `[` `]`) and `events.py`. **Test:** `tests/test_expression.py` (hands from `handgen.posed_hand`; expected values use the `HandState.palm` y, not the generator's centre):
- `test_open_palm_enters_growl_and_maps_height`: after the enter edge → `RoleChanged(h, GROWL)` and `GrowlChanged(1, w)`; palm y 0.10 → w 1.0, 0.46 → 0.0, 0.28 → 0.5 (± 0.01).
- `test_growl_off_when_pose_left`: exit → `RoleChanged(h, FREE)` and `GrowlChanged(0, w_last)`.
- `test_growl_hand_never_plucks`: the GROWL hand's index tip sweeps through a string → no `StringMuted` or `StringPlucked`.
- `test_fist_whammy_relative_to_close_point`: enter with palm y 0.30; palm at 0.40 → `BendChanged(−4.416 ± 0.01)`; at 0.60 → −12.0; at 0.25 → +2.0 (the formula gives +2.016, clamped); at 0.305 → 0.0.
- `test_whammy_springs_back_on_exit_and_on_hand_lost`: exit → `BendChanged(0.0)`; in a second run the hand is dropped (> HAND_LOST_MS) → `BendChanged(0.0)`; while merely stale for 100 ms → no bend event.
- `test_whammy_is_position_based`: a 0.15 s dt spike between frames → bend equals the formula at the new palm y.
- `test_horns_wobble_zones_with_hysteresis`: palm y 0.145 → `WobbleChanged(True, 4)`; 0.235 → 3; 0.325 → 2; 0.415 → 1; from zone 4, y oscillating 0.19 ± 0.01 for 2 s → no further events.
- `test_wobble_sets_growl_depth`: HORNS held → `GrowlChanged(1, w)` as well; exit → `WobbleChanged(False, div)` and `GrowlChanged(0, w)`.
- `test_second_hand_same_pose_is_hold`: both hands make fists → the first is WHAMMY, the second HOLD; moving the HOLD hand emits no `BendChanged`, and its index tip never plucks.
- `test_fist_while_other_pinches_does_not_create_preview`: one hand PINCH_FREE, the other makes a fist (thumb–index ratio 0.2) → no `PreviewChanged`.
- `test_posed_hand_ignores_pinch_and_pinching_hand_ignores_pose`
- `test_exit_to_free_starts_in_cooldown`: leave GROWL with the index tip resting on a string → no `StringMuted` or `StringPlucked` until the tip leaves the catch band and PLUCK_DEBOUNCE_MS has passed.
- `test_tempo_keys_clamp`: `]` × 20 from 150 → `TempoChanged` up to 200, then nothing; `[` → 195.
- `test_expression_send_thresholds`: w jitter ± 0.004 → no `GrowlChanged`; bend jitter ± 0.01 st → none; a return to 0 from −0.015 is sent.

Steps: FAIL → implement → PASS → commit `feat(core): expression roles: growl, whammy, wobble, tempo`.

### Task 3.6: OSC mapping and resync
**Files:** `osc_protocol.py`. **Test:** `tests/test_osc_protocol.py`:
- `test_events_to_osc_mapping_table`: one case per row of Appendix B.3, with exact address and arg types (int, float). `RoleChanged` gives nothing.
- `test_pan_send_threshold`: Δpan 0.01 sends nothing; 0.03 sends one `/as/string/pan`.
- `test_pluck_sends_pan_first_when_changed`
- `test_frame_goes_in_one_bundle_stamped_send_time_plus_latency`: decode the bytes; time tag = send time + `OSC_LATENCY_MS` (± 1 ms), messages in event order (DEC-23).
- `test_resync_events_recreate_all_strings`: 3 strings give 3 `StringCreated` events with current geometry and notes.
- `test_resync_includes_expression`: growl held (1, 0.4), wobble (True, 2), tempo 155, bend −3 → `resync_events()` ends with `TempoChanged(155)`, `WobbleChanged(True, 2)`, `GrowlChanged(1, 0.4)`, `BendChanged(−3)`, in that order, after the `StringCreated` events.

Steps: FAIL → implement → PASS → commit `feat(core): OSC protocol mapping with expression`.

### Task 3.7: Golden scenarios, performance, TD wiring
**Files:** `tests/fixtures/scenario_reel.py`, `tests/fixtures/scenario_metal.py`, `tests/fixtures/golden_reel_osc.json`, `tests/fixtures/golden_metal_osc.json`, `tools/osc_tee.py`; TD via MCP. **Tests:** `tests/test_golden_scenario.py`, `tests/test_perf_interaction.py`.
- **Reel scenario** (about 40 s of synthetic hands):
  1. Create string 1 (D4); catch-snap pluck it; soft slide-off pluck.
  2. Drag B inward (steps up) while the other hand plucks twice, then back out.
  3. Create strings 2–5 at different lengths; strum across 1–5 in one sweep.
  4. Collapse string 3 to delete it; press `c`.
- **Metal scenario** (about 30 s):
  1. Create strings at L 0.95 (E♭2), 0.80 (G2) and 0.70 (A♭2).
  2. Four chugs on string 1: a fast-cross pluck, then catch and back off (rest-mute).
  3. Strum strings 2–3.
  4. Left hand FIST at palm y 0.25, moved to 0.45 over 0.5 s, then opened.
  5. Left hand OPEN, palm swept from y 0.46 to 0.10 over 1 s, then left.
  6. Left hand HORNS at y 0.325 for 1.6 s, then moved to 0.145, then left.
  7. Press `]`.
- `test_golden_reel_scenario` and `test_golden_metal_scenario`: `events_to_osc` output equals the golden file. **Generate each golden once and review it by hand** against its scenario, then commit it and treat changes as reviewable diffs:
  - Reel: message counts, the drag note list from Task 3.3, strum order 1→5.
  - Metal: 4 plucks and 4 mutes on string 1; `/as/bend` falling monotonically to −9.216 (−48 × (0.20 − 0.008)) and then a single 0; `/as/growl` w rising 0 → 1 with depth 1, then depth 0; `/as/wobble` div 2, then 4, then off; `/as/tempo 155`.
- `test_update_24_strings_under_1_5ms`: 24 strings, 2 hands (one plucking, one in a pose), 1000 frames → mean < 1.5 ms.
- TD:
  - Wire `core/engine`, `keys`, the `io` monitor toggle, the resync handler and `io/fx`, with no cook errors.
  - Replay `session_01.jsonl`, `session_02_postures.jsonl` and both scenarios (converted to JSONL) through `Source = replay`, with the tee running. For the scenarios, `out/osc_log.jsonl` must equal the golden files.

Steps: FAIL → implement → PASS → commit `feat: golden scenarios, perf, TD wiring for interaction and expression`.

## 4. Gate G3
| Check | Method | Pass |
|---|---|---|
| Unit tests | `.venv/bin/pytest -q` | all green |
| Golden scenarios | pytest + TD replay through the tee | identical OSC logs for reel and metal |
| Live routine | COBRA with the engine running: create 3 strings, pluck soft and hard, drag-retune up and down, strum, delete one, `c` | the tee log shows the expected messages; sound follows; no phantom strings or plucks; screen and audio recording saved |
| Live metal routine | COBRA: chug on a low string, a power chord, dive with a fist and release, growl sweep with an open palm, wobble with horns at two heights, `]` | the tee log shows bend, growl, wobble and tempo messages as expected; the sound follows the hand; no accidental poses or plucks in 2 minutes of normal play |
| Resync | stop and restart the SC engine during the live routine while a wobble is held | strings sound again after `/as/ready` and the wobble resumes; no errors in TD |
| Performance | `core/perf` log | engine.update < 1.5 ms at 24 strings; TD ≥ 55 fps |
| Evidence | `docs/gates/G3/` | logs, recordings, golden diffs (none) |

## 5. References
[REF-D02](../refs/diagrams/REF-D02_interaction_modes.png), [REF-D12](../refs/diagrams/REF-D12_hand_roles.png), [REF-D03](../refs/diagrams/REF-D03_pluck_state_machine.png), [REF-D09](../refs/diagrams/REF-D09_string_geometry.png), [REF-D05](../refs/diagrams/REF-D05_pitch_rule.png), [REF-D11](../refs/diagrams/REF-D11_expression_mappings.png), [REF-D04](../refs/diagrams/REF-D04_osc_sequence.png), [REF-V01](../refs/video/REF-V01_create_two_hand_pinch.png), [REF-V03](../refs/video/REF-V03_pluck_catch_bend_snap.png), [REF-V04](../refs/video/REF-V04_retune_drag_endpoint.png), [REF-V10](../refs/video/REF-V10_strum.png).

## 6. Risks
| Risk | Mitigation |
|---|---|
| Accidental plucks when a dragged string sweeps across the other hand's fingertip | Acceptable and physical (the reel does it). Tune with COBRA in Phase 5; option `PLUCK_WHILE_GRABBED` (default on). |
| Catch radius too small for tracking jitter | Phase 2 filters; CATCH_RADIUS is tunable (Appendix C range). |
| OSC message order under load | Same-frame messages go in order; the engine tolerates pan/pluck in either order. |
| The whammy anchor feels wrong (the fist closes mid-motion) | The dead zone absorbs small drift. If COBRA wants an absolute mapping (height = bend), it's a one-function change in `expression.py`: record it as a new DEC. |
| Holding a pose is tiring | Poses only need to be held while you want the effect; Phase 5 checks fatigue in the metalstep checklist. |

## 7. Definition of done
Gate G3 is green, both golden files are reviewed and committed, and COBRA has signed off after the live routines.
