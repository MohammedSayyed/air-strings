# Phase 2 Hand Input Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn MediaPipe's raw landmarks into stable, smoothed hands with pinch and the three expression poses (OPEN, FIST, HORNS), plus JSONL record/replay so later phases test without a camera.

**Architecture:** MediaPipe result DAT (after `camera_gate`) → `td_adapter.read_hands()` → `HandInput.update(raw, t)` (track ids, One Euro, pinch, pose) → `list[HandState]`. TD stays thin: one Execute DAT calls the core and fills tables that a minimal overlay draws.

**Tech Stack:** TouchDesigner 2025.33230 · MediaPipe TD plugin v0.6.1 · Python 3.11 venv (pytest, numpy) · `airstrings` core (stdlib + numpy).

**Spec:** `docs/prd/03_PHASE_2_HAND_INPUT.md`, read with brief §4.1, §6, §7, Appendix C.1, C.2, C.6, C.7, and `reference/spike_analysis/handmodel.py`.

## Global Constraints
- Branch `phase-2-hand-input`, cut from `phase-0-foundation` HEAD (90686ae). Phase 1 may run in parallel on its own branch (brief §9).
- Coordinates: frame widths in the mirrored, displayed image; x ∈ [0, 1], y ∈ [0, FRAME_ASPECT] (0.5625), y down. Landmarks are `np.ndarray` shape (21, 3); z in the same units, negative toward the camera, or 0 when the plugin gives none.
- `airstrings` imports stdlib + numpy only; only `td_adapter.py` touches TD (`tests/test_config.py::test_core_has_no_td_imports` enforces it). The core never reads a clock: `t` is passed in (TD `absTime.seconds`, or the recorded t on replay).
- Every threshold comes from `Config` (Appendix C names, lower case). Never type a number into TD or the core.
- Tests first. One commit per task with the PRD's message, ending `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Hard rules (CLAUDE.md): a fist must never start a pinch (index guard); poses are strict to enter (100 ms, still hand), lenient to stay. Don't loosen an enter rule to fix a missed pose without re-counting false poses. Role exclusivity (posed hands never pinch, pinching hands never pose) is Phase 3's `interaction.py`; Phase 2 detectors stay independent.
- TD work goes through the TouchDesigner MCP server. After each change: check cook errors, save `td/AirStrings.toe` by explicit path and delete any `AirStrings.N.toe` (G0 deviation 7), and screenshot into `docs/gates/G2/`.
- Read hands **after** `camera_gate`; camera off = no hands = a hand loss.
- Run tests with `.venv/bin/pytest -q`.

## Review Focus
1. **MediaPipe updates at ~30 Hz, TD calls `update` at 60 Hz with every other frame a repeat.** Expect: reported speed doesn't zig-zag between 0 and 2× and doesn't trip or defeat the stillness gate. Test `test_speed_steady_with_repeated_frames` (Task 2).
2. **Camera switched off mid-pinch or mid-pose** (`camera_gate` yields an empty result forever). Expect: hands go stale, then drop after HAND_LOST_MS; detector state is forgotten, so a hand coming back starts clean with a new id. Test `test_dropped_hand_forgets_pinch_and_pose` (Task 4).
3. **Replay must be deterministic.** Expect: replay feeds every recorded frame once, with its recorded t, so two replays give identical edges whatever TD's fps does. Test `test_replay_edges_identical_twice` (Task 5).
4. **A hand with degenerate size** (wrist on top of the middle MCP, e.g. a hand seen edge-on or garbage from the tracker). Expect: no division by zero, no NaN reaching the filters; ratio and extensions stay finite. Test `test_degenerate_hand_is_finite` (Task 3).
5. **A recording file cut short** (TD quit mid-write leaves a partial last line). Expect: replay yields every complete frame and stops quietly. Test `test_replay_skips_truncated_last_line` (Task 5).

## File map
| File | Responsibility |
|---|---|
| `td/python/airstrings/filters.py` | `OneEuro` (scalar or ndarray, elementwise), `PointFilter2D` |
| `td/python/airstrings/postures.py` | pose metrics, `raw_enter` / `raw_stay`, `PostureDetector` |
| `td/python/airstrings/hands.py` | `RawHand`, `PinchState`, `PinchDetector`, `HandState`, `HandInput` |
| `td/python/airstrings/recording.py` | `HandRecorder`, `HandReplay` |
| `td/python/airstrings/td_adapter.py` | MediaPipe JSON → `RawHand`; states → tables (thin) |
| `tools/replay_report.py` | replays a JSONL through `HandInput`; edge log + `posture_extensions.csv` |
| `tests/fixtures/handgen.py` | synthetic hands ported from `handmodel.py`; sequence helpers |
| `tests/test_filters.py`, `test_hands.py`, `test_pinch.py`, `test_postures.py`, `test_recording.py`, `test_perf_hands.py` | tests |
| `td/AirStrings.toe` | `input/source`, `adapter`, `hands`, `joints`, `edges`, `perf`, `overlay` |
| `docs/gates/G2/` | evidence and `GATE_REPORT.md` |

---

### Task 1: One Euro filter (PRD 2.1)

**Files:** Create `td/python/airstrings/filters.py`; Test `tests/test_filters.py`

**Interfaces:**
- Produces: `OneEuro(min_cutoff: float, beta: float, d_cutoff: float)`; `__call__(t: float, x: float | np.ndarray) -> same type`; `.reset()`; attribute `.dx` (the low-passed derivative, same shape as x, 0 before the second sample). `PointFilter2D(config: Config)` = a `OneEuro` built from `config.one_euro_*`, `__call__(t, p: np.ndarray) -> np.ndarray` (any shape), `.dx`, `.reset()`.

- [ ] **Step 1: Write the failing tests:** the three PRD tests verbatim (`test_one_euro_reduces_jitter_60pct`, `test_one_euro_ramp_lag_under_0_02`, `test_one_euro_handles_irregular_dt`), plus:
```python
def test_point_filter_matches_scalar_filters():           # elementwise on a (21, 3) array
    rng = np.random.default_rng(2); pf = PointFilter2D(DEFAULT)
    fs = [OneEuro(DEFAULT.one_euro_min_cutoff, DEFAULT.one_euro_beta, DEFAULT.one_euro_d_cutoff) for _ in range(63)]
    for k in range(30):
        p = rng.random((21, 3)); out = pf(k / 60, p)
        assert np.allclose(out.ravel(), [f(k / 60, v) for f, v in zip(fs, p.ravel())])
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_filters.py -q`. Expected: FAIL (ImportError).
- [ ] **Step 3: Implement.** Standard One Euro (Casiez 2012), numpy elementwise: `dt = max(t − t_prev, 0.001)`; `alpha(c) = 1 / (1 + 1/(2π·c·dt))`; `dx = lp(dx, (x − x_prev)/dt, alpha(d_cutoff))`; `cutoff = min_cutoff + beta·|dx|`; `x̂ = lp(x̂, x, alpha(cutoff))`. First sample returns x and sets dx = 0.
- [ ] **Step 4:** Run. Expected: 4 passed.
- [ ] **Step 5:** Commit `feat(core): One Euro filters`.

### Task 2: Synthetic hands, tracking ids and dropouts (PRD 2.2)

**Files:** Create `tests/fixtures/handgen.py`, `td/python/airstrings/hands.py` (tracking part); Test `tests/test_hands.py`

**Interfaces:**
- Consumes: `PointFilter2D` (Task 1).
- Produces:
  - `handgen.posed_hand(pose: str, center=(0.5, 0.3), scale=0.12, yaw=0, pitch=0, roll=0, z=True) -> np.ndarray (21, 3)` for `open, fist, horns, point, pinch, relaxed`. Port `hand()`, `transform()`, `pose_at()` (the code, not an import) from `reference/spike_analysis/handmodel.py`. `z=False` zeroes column 2.
  - `handgen.open_hand(center, scale, angle=0)` = `posed_hand("open", center, scale, roll=angle)`.
  - `handgen.pinch_hand(center, scale, ratio, z=True)`: the `pinch` pose with lm4 moved along the line from lm8 toward the open-hand thumb tip so that `|lm4 − lm8| / |lm0 − lm9|` (x, y) == ratio. (PRD says `closure`; a ratio is what the pinch tests need.)
  - `handgen.jitter(lm, sigma, rng) -> np.ndarray`; `handgen.sequence(frames: list[list[np.ndarray]], fps=60, t0=0.0, labels=("Left", "Right")) -> list[tuple[float, list[RawHand]]]`.
  - `RawHand(label: str, score: float, landmarks: np.ndarray)` (frozen dataclass).
  - `HandState(id: int, t: float, landmarks: np.ndarray, stale: bool, pinch: PinchState | None, posture: PostureState | None, index_tip: tuple[float, float], thumb_tip: tuple[float, float], palm: tuple[float, float], speed: float, label: str)`. `pinch` / `posture` stay `None` until Tasks 3 and 4 fill them.
  - `HandInput(config).update(raw: list[RawHand], t: float) -> list[HandState]`, sorted by id.

- [ ] **Step 1: Write the failing tests:** the PRD's six (`test_stable_ids_across_frames`, `test_identity_swap_keeps_stable_ids`, `test_hand_dropout_holds_for_hand_lost_ms`, `test_third_hand_ignored`, `test_coordinates_in_frame_widths`, `test_palm_and_speed`) with the PRD's values (ids {1, 2}; missing 100 ms → stale with frozen landmarks, 200 ms → gone, reappearing → id 3; speed 1.2 ± 0.1 W/s after 0.5 s at 0.02 W/frame, 60 fps), plus:
```python
def test_speed_steady_with_repeated_frames():             # 30 Hz results, each repeated on two 60 Hz TD frames
    hi = HandInput(DEFAULT); speeds = []
    for k in range(120):
        x = 0.3 + 0.6 * (k // 2) / 30                     # true speed 0.6 W/s
        s = hi.update([RawHand("Right", 0.9, posed_hand("relaxed", (x, 0.3)))], k / 60)
        speeds.append(s[0].speed)
    assert all(0.45 <= v <= 0.75 for v in speeds[60:])
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement the tracking part of `HandInput`.**
  - Match: greedy nearest raw wrist (lm0, x y) to each track's last raw wrist, distance ≤ `hand_match_max_dist`. Unmatched raw hands start new tracks (ids from 1, never reused) only while there are fewer than `max_hands` tracks, stale ones included; higher score first.
  - Each track has one `PointFilter2D` over the (21, 3) landmarks. An unmatched track turns stale and keeps its last filtered landmarks; it drops once `t − last_seen > hand_lost_ms / 1000`.
  - `palm` = mean of lm 0, 5, 9, 13, 17 (x, y); `index_tip` = lm8, `thumb_tip` = lm4 (x, y), all filtered.
  - `speed` = `hypot(filter.dx[0, 0], filter.dx[0, 1])`: the One Euro's own derivative, low-passed at `one_euro_d_cutoff`. That low-pass keeps 30-into-60 Hz repeats and dt spikes smooth (Review Focus 1). A stale hand reports speed 0.
- [ ] **Step 4:** Run. Expected: 7 passed.
- [ ] **Step 5:** Commit `feat(core): stable hand tracking with dropout handling`.

### Task 3: Pinch detector (PRD 2.3)

**Files:** Modify `hands.py`; Create `td/python/airstrings/postures.py` (metrics only: `FINGERS`, `finger_extension`, `metric_mode`, `hand_size`); Test `tests/test_pinch.py`

**Interfaces:**
- Produces: `postures.FINGERS = ("index", "middle", "ring", "pinky")`; `finger_extension(lm, finger, mode, config=DEFAULT) -> float` and `hand_size(lm) -> float`, ported from `handmodel.extension` / `hand_size` (the 2D mode divides by `dict(config.nominal_reach)[finger]`; the PRD's 3-argument call still works); `metric_mode(lm, config) -> "3d" | "2d"` ("3d" if any z ≠ 0, unless `config.posture_metric` forces it). `PinchState(active: bool, point: tuple[float, float], ratio: float, edge: str | None)`. `PinchDetector(config)` with `.update(hand_id, landmarks, stale, t) -> PinchState` and `.forget(hand_id)`. `HandInput` fills `HandState.pinch`.

- [ ] **Step 1: Write the failing tests:** the PRD's eight (`test_pinch_on_off_hysteresis`, `test_pinch_needs_min_frames`, `test_pinch_point_is_midpoint`, `test_pinch_ratio_scale_invariant`, `test_no_pinch_flicker_with_jitter`, `test_stale_hand_keeps_pinch_state`, `test_fist_is_not_a_pinch` over the six REF-D10 views × z/no-z, `test_pinch_still_works_without_z`) with the PRD's values, plus:
```python
def test_degenerate_hand_is_finite():                     # wrist on the middle MCP
    lm = posed_hand("pinch"); lm[9] = lm[0]
    s = PinchDetector(DEFAULT).update(1, lm, False, 0.0)
    assert np.isfinite(s.ratio) and all(np.isfinite(finger_extension(lm, f, m)) for f in FINGERS for m in ("3d", "2d"))
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** ratio = `|lm4 − lm8|` / `max(hand_size, 1e-9)` (x, y). A switch needs `pinch_min_frames` consecutive frames past the threshold (on < `pinch_on_ratio`, off > `pinch_off_ratio`). An `on` also needs `finger_extension(lm, "index", metric_mode(lm, config)) ≥ pinch_index_ext_min` on the switching frame. Stale: return the held state with `edge=None` and don't count frames. `point` = midpoint of lm4 and lm8 (x, y).
- [ ] **Step 4:** Run. Expected: all pass (`test_fist_is_not_a_pinch` must pass in all 12 cases; if a view fails, stop and report it, don't widen the guard).
- [ ] **Step 5:** Commit `feat(core): pinch detection with hysteresis and fist guard`.

### Task 4: Poses (PRD 2.4)

**Files:** Modify `postures.py`, `hands.py`; Test `tests/test_postures.py`

**Interfaces:**
- Consumes: `finger_extension`, `metric_mode`, `hand_size` (Task 3).
- Produces: `Posture(Enum)`: NONE, OPEN, FIST, HORNS; `thumb_out(lm)`, `palm_area(lm)`, `spread_deg(lm)` (ported); `raw_enter(lm, mode, config) -> Posture`; `raw_stay(posture, lm, mode, config) -> bool`; `PostureState(posture: Posture, edge: str | None, since: float)`; `PostureDetector(config)` with `.update(hand_id, lm, stale, speed, t) -> PostureState` and `.forget(hand_id)`. `HandInput` fills `HandState.posture` and calls both detectors' `forget` when a track drops.

- [ ] **Step 1: Write the failing tests:** the PRD's block verbatim (`VIEWS`, `EXPECT`, `test_postures_recognised_across_views`, `test_extension_values_match_the_model`), and bodies for its stubs with these values:
  - `test_relaxed_hand_never_enters`: `posed_hand("relaxed")`, every view, z on and off, 3 s at 60 fps, speed 0 → no `enter`.
  - `test_enter_needs_dwell_and_stillness`: OPEN still for 60 ms → NONE; for 120 ms → exactly one `enter`; held 300 ms at speed 1.5 → NONE.
  - `test_stay_is_lenient`: enter OPEN, then feed `relaxed` → still OPEN; then `point` (three fingers curled) → one `exit`, 100 ms after the first `point` frame (±1 frame).
  - `test_exit_needs_100ms`: OPEN entered, 2 frames of `fist`, then `open` → no exit.
  - `test_stale_hand_freezes_posture`: OPEN entered; 100 ms of `stale=True` with fist landmarks → OPEN, no edges.
  - `test_no_posture_flicker_with_jitter`: `lm = (1 − a)·posed_hand("open") + a·posed_hand("relaxed")`, with `a` bisected in the test so `min(ext) == open_ext_min` ± 0.005, plus `jitter(σ = 0.03 × hand size)`, 3 s still → ≤ 1 edge.
  - `test_fast_plucking_motion_never_enters`: `point` sweeping at 2 W/s through `HandInput`, alternating with 3 `fist` frames every 10; motion begins 0.3 s before the first fist frame → no `enter`.
  - `test_dropped_hand_forgets_pinch_and_pose` (through `HandInput`): FIST entered and pinch-free; then 0.3 s of `[]` → hand gone; an `open` hand returns → new id, posture NONE, no `exit` edge reported for the old id.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement** the formulas and the T thresholds of `handmodel.py`, reading `Config` (`open_ext_min, ext_min, curl_max, thumb_out_min, palm_area_min, spread_min_deg, open_stay_palm_area, fist_stay_ext_max, horns_stay_ext_min, horns_stay_curl_max`). `PostureDetector` per hand:
  - NONE: a candidate = `raw_enter(...)` with `speed ≤ posture_still_speed`. The same candidate since `pending_since`; enter when `t − pending_since ≥ posture_enter_s − 1e-9` (edge `enter`, `since = t`). Any other frame resets the pending candidate.
  - Posed P: `raw_stay(P)` clears `out_since`; otherwise `out_since` starts; exit when `t − out_since ≥ posture_exit_s − 1e-9` (edge `exit`, NONE, `since = t`).
  - Stale: return the held state with `edge=None`; touch no timers.
- [ ] **Step 4:** Run the whole suite. Expected: all pass. If a REF-D10 view fails, stop and write it up for COBRA; don't move thresholds.
- [ ] **Step 5:** Commit `feat(core): hand poses (open, fist, horns) with dwell and stay rules`.

### Task 5: Record, replay and the replay report (PRD 2.5)

**Files:** Create `td/python/airstrings/recording.py`, `tools/replay_report.py`; Test `tests/test_recording.py`

**Interfaces:**
- Consumes: `RawHand`, `HandInput` (Tasks 2–4).
- Produces: `HandRecorder(path)` with `.write(t, raw)` and `.close()` (line format exactly as P2-R08, flushed per line); `HandReplay(path).frames() -> Iterator[tuple[float, list[RawHand]]]`. `tools/replay_report.py <session.jsonl> [--csv out.csv]` prints one edge per line (`t id kind edge posture`, kind ∈ pinch/pose), then a count per kind/edge; `--csv` writes per frame per hand: `t, id, stale, posture, pinch_active, pinch_ratio, ext_index, ext_middle, ext_ring, ext_pinky, thumb_out, palm_area, spread_deg, speed, mode`. It exposes `edges(path) -> list[tuple]` for the test.

- [ ] **Step 1: Write the failing tests:** the PRD's `test_record_replay_roundtrip` and `test_replay_accepts_2d_files`, plus:
  - `test_replay_skips_truncated_last_line`: 10 good lines + `'{"t": 0.2, "ha'` → 10 frames, no exception.
  - `test_replay_edges_identical_twice`: record a `handgen.sequence` with one pinch and one FIST entry (`tmp_path`), then `replay_report.edges(path)` twice → equal lists with exactly 1 pinch `on`, 1 pinch `off`, 1 pose `enter`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement with `json`. Replay converts `lm` to `np.asarray(float)`; a (21, 2) array gets a zero z column. Only a JSON error on the **last** line is skipped; an error elsewhere raises, naming the line number.
- [ ] **Step 4:** Run. Expected: all pass.
- [ ] **Step 5:** Commit `feat(core): hand record/replay (JSONL, x y z)`.

### Task 6: Performance test, TD adapter and overlay (PRD 2.6 Steps 1–3)

**Files:** Create `td/python/airstrings/td_adapter.py`, `tests/test_perf_hands.py`; Modify `td/AirStrings.toe` (via MCP); possibly `config.py` + Appendix C.6 (see the open question)

**Interfaces:**
- Consumes: everything above.
- Produces: `td_adapter.parse_hands(text: str, config) -> list[RawHand]` (pure, no `td` use); `read_hands(source_op) -> list[RawHand]` = `parse_hands(source_op.text, DEFAULT)`; `hands_to_tables(states, hands_dat, joints_dat)` (the PRD lists one dat; the overlay also needs all 21 joints). Replay is handled in the `adapter` DAT with `HandReplay`, not in `read_hands`.

- [ ] **Step 1: Write `test_hand_pipeline_under_1ms`** (PRD values: 2 hands × 1000 frames, pinch and poses on, mean `update` time < 1.0 ms, `time.perf_counter` in the test only). Run it; optimise with numpy only if it fails.
- [ ] **Step 2: Inspect the plugin live** (camera on, COBRA's hands in view; ask COBRA first). Save one `camera_gate` result as `tests/fixtures/mediapipe_hands_sample.json` (landmarks only, no image). Note: are `z` values non-zero? are world landmarks present? which y direction? Write the mapping table and the answers in the `td_adapter` docstring. Expected conversion per P2-R02: x as is, y × `frame_aspect` (flip if the plugin is y-up), z × 1 (it's already width-normalised); no z → 0.
- [ ] **Step 3: Test the parser:** `test_parse_hands_sample` in `tests/test_td_adapter.py`: the sample gives the hand count it shows; landmarks are (21, 3), inside [0, 1] × [0, `frame_aspect`]; `parse_hands('{}')` (or the camera-off `no_hands` text) → `[]`. Implement `parse_hands`. PASS.
- [ ] **Step 4: Build in TD via MCP** under `/project1/input`:
  - custom pars `Source` (menu live/replay), `Replayfile` (file), `Record` (toggle) and `Recordfile` (file). Record isn't in the PRD; it is how the Task 7 sessions get made.
  - `adapter` (Execute DAT, Frame Start). Live: `t = absTime.seconds`, `raw = read_hands(op('camera_gate'))`; when `Record` is on, `HandRecorder.write(t, raw)`. Replay: exactly one recorded frame per TD frame with its **recorded** t (deterministic, Review Focus 3); at the end of the file it stops (no hands). Then `HandInput.update`, `hands_to_tables`, append pinch/pose edges to `edges` (t, id, kind, edge), and the call's `perf_counter` ms to `perf` (Constant/Script CHOP, channel `adapter_ms`).
  - `hands` Table DAT with the PRD's 18 columns; `joints` Table DAT (id, i, x, y).
  - `overlay`: Script SOP (bones from `joints`, 21 MediaPipe connections, y drawn as `frame_aspect − y`), instanced circles for joints and for thumb/index rings (`ring_idle` / `ring_pinch`), a palm ring at `role_ring_radius` in the pose's `role_colors` entry (OPEN→GROWL, FIST→WHAMMY, HORNS→WOBBLE), a Text TOP per hand (id, pose, four extensions), Render TOP with an orthographic Camera COMP covering x ∈ [0, 1], y ∈ [0, `frame_aspect`], composited over the camera.
  - Check: no cook errors; a dot at lm8 sits on COBRA's fingertip (PRD risk 1); `perf` mean < 1 ms. Save; screenshot `docs/gates/G2/td_overlay.png` (COBRA decides whether a frame showing them is committed, as in G0 question 3).
- [ ] **Step 5:** Commit `feat(td): hand input adapter, overlay, poses, record/replay` (the PRD's message; Task 7 adds the sessions in a second commit).

### Task 7: Live sessions and gate G2 (PRD 2.6 Step 4, PRD §4)

**Files:** Create `tests/fixtures/live/session_01.jsonl`, `tests/fixtures/live/session_02_postures.jsonl`, `docs/gates/G2/*`

Needs COBRA at the camera for every live row.
- [ ] **Step 1:** Record `session_01` (60 s: pinches, plucking motions, crossing hands) and `session_02_postures` (per hand 10 deliberate OPEN, FIST, HORNS each, then 60 s of plucking, drawing, relaxed hovering) with `Record`.
- [ ] **Step 2:** Replay both with `Source = replay`, twice; overlay matches; dump `edges` from both runs and diff them (identical). Run `python tools/replay_report.py tests/fixtures/live/session_02_postures.jsonl --csv docs/gates/G2/posture_extensions.csv` and save its edge logs to `docs/gates/G2/edges_session_0N.txt`.
- [ ] **Step 3:** Live gate rows per PRD §4: 20/20 pinches; 0 false pinches in 30 s of pointing, waving, plucking and fists; 60/60 poses within 300 ms; 0 false poses in the 60 s; 5 hand crossings without an id swap; `perf` CSV (`docs/gates/G2/perf.csv`) and TD fps ≥ 55. Margins: check every C.7 threshold against `posture_extensions.csv`. If one is on the wrong side, put the proposed value in "Questions for COBRA"; don't change Config.
- [ ] **Step 4:** `.venv/bin/pytest -q | tee docs/gates/G2/pytest.txt`; write `docs/gates/G2/GATE_REPORT.md` from the template (deviations so far: `pinch_hand` takes a ratio; `hands_to_tables` also fills `joints`; `parse_hands` is tested; the `Record` pars; replay lives in the `adapter` DAT).
- [ ] **Step 5:** Commit `docs(gates): G2 report, live sessions and evidence`. Ask COBRA for sign-off; Phase 3 waits for it.

## Open question for COBRA (before Task 6 Step 4)
The overlay needs four sizes that have no Config name: bone width 3 px, joint radius 4 px, tip ring radius 9 px, ring stroke 2 px (P4-R02 and the C.6 RING_IDLE note). CLAUDE.md bans typed numbers. Proposal: add `BONE_WIDTH`, `JOINT_RADIUS`, `RING_RADIUS`, `RING_STROKE` to Appendix C.6 and `Config`, and update `test_config_has_every_appendix_c_name` (99 → 103) in the Task 6 commit.
