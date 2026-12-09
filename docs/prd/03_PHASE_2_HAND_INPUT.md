# Phase 2: Hand input (PRD + implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn MediaPipe's raw landmarks into stable, smoothed hands. Detect pinches and the three expression poses (open palm, fist, horns) reliably, and add record/replay so every later phase can be tested without a camera.
**Architecture:** MediaPipe plugin → `td_adapter.read_hands()` → `HandInput.update(raw, t)` (tracking ids, One Euro filters, pinch, pose) → `list[HandState]`, consumed by Phase 3. A minimal debug overlay proves it on screen.
**Tech stack:** TouchDesigner 2025 + MediaPipe plugin; `airstrings` (stdlib + numpy); pytest.
**Spec:** brief §4.1 (coordinates), §6 (pinch and pose definitions), §7 (module contracts), Appendix C.1, C.2 and C.7, [REF-D10](../refs/diagrams/REF-D10_hand_postures.png), `reference/spike_analysis/handmodel.py` (the synthetic hand model and the pose rules, checked in 6 views × 2 metric modes).

## Global constraints
- Coordinates are frame widths in the mirrored, displayed image: x ∈ [0, 1], y ∈ [0, FRAME_ASPECT], y down. **Landmarks are (21, 3)**: z is the plugin's depth in the same units (negative toward the camera, wrist origin), or 0 when the plugin gives none.
- **One** place maps plugin channel names to landmarks: `td_adapter.py`. Inspect the plugin's actual output (for example helper channels like `H1_pinch_distance`, per-landmark `H1_index_fingertip_x/y/z`, world landmarks, or its JSON DAT) and record the mapping table in the adapter's docstring, **including whether z (or world landmarks) is available**. Our pinch and poses use our own measurements, not the plugin's helpers or its gesture classifier.
- The core never reads the clock; `t` (seconds, TD `absTime.seconds`) is always passed in.
- **The camera can be off** (Camera switch on `/project1/input`, off when the project opens; G0 deviation 10). Read hands after `camera_gate`, which gives no hands while off. Switching off is a hand loss: hands drop, and any pinch or pose ends.

## Review focus (this phase)
1. MediaPipe swaps Left/Right labels when hands cross → ids must follow positions, not labels.
2. A hand vanishes for 3–8 frames (motion blur) → hold it for HAND_LOST_MS with `stale=True`, then drop it; pinch and pose don't change while stale.
3. Pinch ratio or finger extension hovering near a threshold → no flicker (hysteresis, min frames, enter/stay rules).
4. Irregular dt (TD hitch) → One Euro uses real dt and never divides by zero (dt clamped to ≥ 1 ms); wrist speed uses max(dt, DT_MIN).
5. **A pose firing by accident:** a relaxed hovering hand read as OPEN, a fist read as a pinch, or a fast plucking hand passing through FIST. The enter rules, the 100 ms dwell, the stillness gate and the pinch index guard exist for exactly this; G2 counts false entries live.

---

## 1. Requirements
| ID | Requirement |
|---|---|
| P2-R01 | MediaPipe: hands only, max 2, flip ON, 1280×720. |
| P2-R02 | `RawHand(label, score, landmarks)` with `landmarks: np.ndarray` of shape (21, 3) in frame widths. The adapter converts the plugin's normalized coordinates: x as-is; y × FRAME_ASPECT (and flip y if the plugin is y-up; verify against the image); z scaled like x. No z → zeros. |
| P2-R03 | `HandInput` assigns stable ids by nearest-wrist matching (max jump HAND_MATCH_MAX_DIST), keeps unmatched tracks for HAND_LOST_MS as stale, and keeps at most 2 tracks. |
| P2-R04 | One Euro filter on all 21 landmarks, x, y and z (ONE_EURO_*). Jitter on a still hand drops ≥ 60 %; lag on a 1 W/s move is ≤ 0.02 W. |
| P2-R05 | Pinch per brief §6: ratio = \|lm4 − lm8\| / \|lm0 − lm9\| (x, y), on < 0.25, off > 0.40, 2-frame debounce; point = midpoint(lm4, lm8); edges `on` / `off`. **An `on` edge needs `finger_extension(lm, "index") ≥ PINCH_INDEX_EXT_MIN` (0.45)**, so a fist never starts a pinch. |
| P2-R06 | **Poses** per brief §6 and Appendix C.7. `finger_extension` is 3D straightness when z is present, or the 2D reach fraction otherwise (POSTURE_METRIC = auto). `raw_enter` returns OPEN, FIST, HORNS or NONE with the strict enter rules; `raw_stay` applies the lenient stay rules. `PostureDetector` enters a pose only after `raw_enter` has returned it for POSTURE_ENTER_S with the wrist speed ≤ POSTURE_STILL_SPEED the whole time. It leaves after `raw_stay` has been false for POSTURE_EXIT_S, emits edges `enter` / `exit`, and freezes while the hand is stale. |
| P2-R07 | `HandState(id, t, landmarks, stale, pinch, posture, index_tip, thumb_tip, palm, speed, label)` is the only thing Phase 3 sees. `palm` = mean of landmarks 0, 5, 9, 13, 17 (x, y); `speed` = filtered wrist speed in W/s. |
| P2-R08 | **Record and replay:** `HandRecorder` writes raw hands to JSONL, one line per frame: `{"t": float, "hands": [{"label": str, "score": float, "lm": [[x, y, z], …21]}]}`. `HandReplay(path)` yields `(t, list[RawHand])` and accepts v1 files with `[x, y]` (z = 0). TD `input` has a `Source` menu (`live` / `replay`) and a replay-file parameter. |
| P2-R09 | Debug overlay over the camera: bones (21 MediaPipe connections), joints, and rings on thumb and index tips (white when idle, orange when pinching). A palm ring in the pose colour (Appendix C.6 ROLE_COLORS) shows while a pose is held. The overlay text shows each hand's id, pose and the four extensions. It roughly matches [REF-V08](../refs/video/REF-V08_hand_overlay_style.png); Phase 4 polishes it. |
| P2-R10 | Performance: adapter + `HandInput.update` (pinch and poses included) < 1.0 ms per frame for 2 hands (pytest benchmark and in-TD `perf_counter` log). |

Bone connections (MediaPipe order): (0,1) (1,2) (2,3) (3,4) (0,5) (5,6) (6,7) (7,8) (5,9) (9,10) (10,11) (11,12) (9,13) (13,14) (14,15) (15,16) (13,17) (0,17) (17,18) (18,19) (19,20).

## 2. Files and interfaces
| File | Public names |
|---|---|
| `td/python/airstrings/filters.py` | `OneEuro(min_cutoff, beta, d_cutoff)` with `__call__(t: float, x: float) -> float` and `.reset()`; `PointFilter2D(config)` with `__call__(t, p: np.ndarray) -> np.ndarray` (works on any length, used for x, y, z) |
| `td/python/airstrings/postures.py` | `Posture` (enum NONE, OPEN, FIST, HORNS); `FINGERS = ("index", "middle", "ring", "pinky")`; `finger_extension(lm, finger, mode) -> float`; `metric_mode(lm, config) -> str` ("3d" if any z ≠ 0, else "2d", unless forced); `thumb_out(lm) -> float`; `palm_area(lm) -> float`; `spread_deg(lm) -> float`; `raw_enter(lm, mode, config) -> Posture`; `raw_stay(posture, lm, mode, config) -> bool`; `PostureState(posture, edge, since)`; `PostureDetector(config)` with `.update(hand_id, lm, stale, speed, t) -> PostureState` and `.forget(hand_id)` |
| `td/python/airstrings/hands.py` | `RawHand`, `PinchState(active: bool, point: tuple[float, float], ratio: float, edge: str \| None)`, `HandState`, `PinchDetector(config)` with `.update(hand_id, landmarks, stale, t) -> PinchState`, `HandInput(config)` with `.update(raw: list[RawHand], t: float) -> list[HandState]` |
| `td/python/airstrings/recording.py` | `HandRecorder(path)` with `.write(t, raw)` and `.close()`; `HandReplay(path)` with `.frames() -> Iterator[tuple[float, list[RawHand]]]` |
| `td/python/airstrings/td_adapter.py` | `read_hands(source_op) -> list[RawHand]` (live or replay), `hands_to_tables(states, dat)` |
| `tests/fixtures/handgen.py` | `open_hand(center, scale, angle=0) -> np.ndarray`, `pinch_hand(center, scale, closure) -> np.ndarray`, **`posed_hand(pose, center, scale, yaw=0, pitch=0, roll=0, z=True) -> np.ndarray` (21, 3)** for poses `open, fist, horns, point, pinch, relaxed` (port `hand()`, `transform()` and `pose_at()` from `reference/spike_analysis/handmodel.py`), `jitter(lm, sigma, rng)`, `sequence(...)` helpers producing `list[tuple[t, list[RawHand]]]` |

TD network additions (under `/project1/input`):
- `source` (custom par menu);
- `adapter` (Execute DAT, onFrameStart → `HandInput.update`);
- `hands` (Table DAT: id, stale, pinch_active, pinch_ratio, pinch_x, pinch_y, index_x, index_y, thumb_x, thumb_y, posture, ext_index, ext_middle, ext_ring, ext_pinky, palm_x, palm_y, speed);
- `overlay` (Script SOP + instancing + Render TOP + orthographic Camera COMP covering x ∈ [0, 1], y ∈ [0, FRAME_ASPECT]).

## 3. Tasks

### Task 2.1: One Euro filter
**Files:** `filters.py`; test `tests/test_filters.py`.
- [ ] **Step 1: Write the failing tests:**
```python
def test_one_euro_reduces_jitter_60pct():
    rng = np.random.default_rng(1); f = OneEuro(1.5, 6.0, 1.0)
    xs = 0.5 + rng.normal(0, 0.003, 600); ts = np.arange(600) / 60
    ys = [f(t, x) for t, x in zip(ts, xs)]
    assert np.std(ys[60:]) <= 0.4 * np.std(xs[60:])

def test_one_euro_ramp_lag_under_0_02():
    f = OneEuro(1.5, 6.0, 1.0); ts = np.arange(120) / 60; xs = 0.1 + 1.0 * ts
    ys = [f(t, x) for t, x in zip(ts, xs)]
    assert abs(xs[-1] - ys[-1]) <= 0.02

def test_one_euro_handles_irregular_dt():
    f = OneEuro(1.5, 6.0, 1.0)
    for t in [0, 0.016, 0.016, 0.15, 0.151, 0.4]:     # repeated and large gaps
        assert np.isfinite(f(t, 0.5))
```
- [ ] **Step 2:** Run. Expected: FAIL. **Step 3:** Implement (standard One Euro; dt = max(t − t_prev, 0.001)). **Step 4:** PASS. **Step 5:** Commit `feat(core): One Euro filters`.

### Task 2.2: Hand tracking ids and dropouts
**Files:** `hands.py` (`RawHand`, `HandInput` tracking part), `tests/fixtures/handgen.py`; test `tests/test_hands.py`.
- [ ] **Step 1: Write the failing tests:**
  - `test_stable_ids_across_frames`: two hands moving smoothly for 2 s keep ids {1, 2}.
  - `test_identity_swap_keeps_stable_ids`: raw labels swap at frame 30 while positions stay continuous; ids are unchanged.
  - `test_hand_dropout_holds_for_hand_lost_ms`: a hand is missing for 100 ms, so it is still present with `stale=True` and landmarks frozen. Missing for 200 ms, it is gone. When it reappears it gets a new id.
  - `test_third_hand_ignored`: 3 raw hands, so 2 tracks; the two existing ids survive.
  - `test_coordinates_in_frame_widths`: landmarks stay inside [0, 1] × [0, FRAME_ASPECT] for generated hands, and z passes through.
  - `test_palm_and_speed`: `palm` is the mean of landmarks 0, 5, 9, 13, 17; a hand moved 0.02 W per frame at 60 fps reports speed 1.2 ± 0.1 W/s once filtered.
- [ ] **Steps 2–5:** run (FAIL) → implement → PASS → commit `feat(core): stable hand tracking with dropout handling`.

### Task 2.3: Pinch detector
**Files:** `hands.py` (`PinchDetector`, `PinchState`, `HandState` assembly); test `tests/test_pinch.py`.
- [ ] **Step 1: Write the failing tests:**
  - `test_pinch_on_off_hysteresis`: closure ramps open → closed → open, giving exactly one `on` edge at ratio < 0.25 and one `off` edge at ratio > 0.40.
  - `test_pinch_needs_min_frames`: a 1-frame dip below 0.25 gives no edge.
  - `test_pinch_point_is_midpoint`: point == (lm4 + lm8) / 2 (x, y) ± 1e-9.
  - `test_pinch_ratio_scale_invariant`: the same pose at scale 0.08 W and 0.16 W gives ratios within 2 %.
  - `test_no_pinch_flicker_with_jitter`: ratio hovering at 0.30 ± noise (σ = 0.03) for 3 s gives ≤ 1 edge.
  - `test_stale_hand_keeps_pinch_state`: pinch active, then the hand goes stale for 100 ms, so active stays true and no edges fire.
  - `test_fist_is_not_a_pinch`: `posed_hand("fist")` (its thumb–index ratio is 0.12–0.33) held for 1 s in all six views of REF-D10, in both z and no-z modes → no `on` edge.
  - `test_pinch_still_works_without_z`: `posed_hand("pinch", z=False)` → one `on` edge.
- [ ] **Steps 2–5:** FAIL → implement (the index guard uses `postures.finger_extension`, so write `finger_extension` in Task 2.4 Step 3 first if you run the tasks in order; it is a pure function) → PASS → commit `feat(core): pinch detection with hysteresis and fist guard`.

### Task 2.4: Poses
**Files:** `postures.py`; extend `hands.py` (`HandState.posture`); test `tests/test_postures.py`.
**Interfaces:**
- Consumes: `tests/fixtures/handgen.posed_hand`.
- Produces: `PostureState` on every `HandState`; Phase 3 reacts to `edge == "enter"` / `"exit"`.

- [ ] **Step 1: Write the failing tests:**
```python
VIEWS = [(0, 0), (35, 0), (-35, 0), (0, 30), (0, -25), (-35, 20)]          # (yaw, pitch) as in REF-D10
EXPECT = {"open": Posture.OPEN, "fist": Posture.FIST, "horns": Posture.HORNS, "point": Posture.NONE, "pinch": Posture.NONE, "relaxed": Posture.NONE}

@pytest.mark.parametrize("pose", list(EXPECT))
@pytest.mark.parametrize("z", [True, False])
def test_postures_recognised_across_views(pose, z):
    for yaw, pitch in VIEWS:
        lm = posed_hand(pose, (0.5, 0.3), 0.12, yaw=yaw, pitch=pitch, z=z)
        assert raw_enter(lm, "3d" if z else "2d", DEFAULT) == EXPECT[pose]

def test_extension_values_match_the_model():                       # numbers printed on REF-D10
    lm = posed_hand("fist", (0.5, 0.3), 0.12)
    assert all(0.30 <= finger_extension(lm, f, "3d") <= 0.45 for f in FINGERS)
    lm = posed_hand("open", (0.5, 0.3), 0.12)
    assert all(finger_extension(lm, f, "3d") >= 0.99 for f in FINGERS) and spread_deg(lm) >= 33

def test_relaxed_hand_never_enters():                               # 3 s still, both modes, all views → no enter edge
    ...

def test_enter_needs_dwell_and_stillness():
    # OPEN held still 60 ms → NONE; 120 ms → one "enter"; held 300 ms while moving at 1.5 W/s → NONE
    ...

def test_stay_is_lenient():                                         # enter OPEN, then relax fingers → still OPEN; curl one → exit after 100 ms
    ...

def test_exit_needs_100ms():                                        # a 2-frame dropout of the pose → no exit
    ...

def test_stale_hand_freezes_posture():                              # OPEN entered; hand stale 100 ms while its frozen landmarks look like a fist → still OPEN, no edges
    ...

def test_no_posture_flicker_with_jitter():                         # extension noise σ = 0.03 around OPEN_EXT_MIN for 3 s → ≤ 1 edge
    ...

def test_fast_plucking_motion_never_enters():                      # "point" swept through at 2 W/s, passing through fist-like frames → no enter
    ...
```
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement per Appendix C.7. Port the formulas from `reference/spike_analysis/handmodel.py` (`extension`, `thumb_out`, `palm_area`, `spread_deg`, `raw_enter`, `raw_stay`), with thresholds read from `Config`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit `feat(core): hand poses (open, fist, horns) with dwell and stay rules`.

### Task 2.5: Record and replay
**Files:** `recording.py`; test `tests/test_recording.py`.
- [ ] **Step 1: Write the failing tests:** `test_record_replay_roundtrip` (100 frames written, then read back with identical t, labels, scores and landmarks (±1e-6), z included); `test_replay_accepts_2d_files` (a line with `[x, y]` landmarks gives z = 0).
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit `feat(core): hand record/replay (JSONL, x y z)`.

### Task 2.6: TD wiring, overlay, performance
**Files:** `td_adapter.py`, `td/AirStrings.toe` (via MCP); test `tests/test_perf_hands.py`.
- [ ] **Step 1: Write the failing test** `test_hand_pipeline_under_1ms`: 2 hands × 1000 frames through `HandInput.update` (pinch and poses on), mean < 1.0 ms.
- [ ] **Step 2:** Run (FAIL or PASS) and optimise with vectorised numpy if needed.
- [ ] **Step 3:** In TD via MCP, build `input/source`, `adapter`, `hands` table and `overlay` as specified, with no cook errors. Record in the adapter docstring whether the plugin gives z or world landmarks, and which channels you used. Log `adapter` time per frame (`perf_counter`) to `input/perf` (CHOP), giving mean < 1 ms.
- [ ] **Step 4:** Record two live sessions:
  - `tests/fixtures/live/session_01.jsonl`: 60 s of pinches, plucking motions and crossing hands.
  - `tests/fixtures/live/session_02_postures.jsonl`: per hand, 10 deliberate entries each of OPEN, FIST and HORNS, then 60 s of plucking, drawing and relaxed hovering.
  - Replay both through `Source = replay` and confirm the overlay looks the same.
  - Write `docs/gates/G2/posture_extensions.csv`: per-frame extensions and pose, from session_02.
- [ ] **Step 5:** Commit `feat(td): hand input adapter, overlay, poses, record/replay`.

## 4. Gate G2
| Check | Method | Pass |
|---|---|---|
| Unit tests | `.venv/bin/pytest -q` | all green |
| Pinch reliability | live: 10 deliberate pinches per hand | 20/20 detected, ring turns orange each time |
| False pinches | live: 30 s of pointing, waving, plucking motions **and fists** | 0 `on` edges (log the edges) |
| Pose reliability | live (session_02): 10 deliberate entries per pose per hand | 60/60 entered within 300 ms of making the pose; the palm ring shows each time |
| False poses | live (session_02): 60 s of plucking, drawing and relaxed hovering | 0 `enter` edges (log them) |
| Real-hand margins | `posture_extensions.csv` | the extensions in deliberate poses and in relaxed hovering sit on the right side of every C.7 threshold. If not, propose new thresholds in the gate report (Questions for COBRA) instead of silently changing them. |
| Identity | live: cross hands 5 times | ids never swap (overlay shows the id per hand) |
| Overlay | screenshot vs REF-V08 | bones, joints and rings present and placed on the hands; pose ring and text shown |
| Performance | `input/perf` | adapter + update < 1 ms; TD ≥ 55 fps |
| Replay | session_01 and session_02 replayed | the overlay replays the sessions; the events log is identical across two replays |
| Evidence | `docs/gates/G2/` | screenshots, edge logs, perf CSV, posture CSV, session JSONLs committed |

## 5. References
[REF-V08](../refs/video/REF-V08_hand_overlay_style.png) (overlay), [REF-V01](../refs/video/REF-V01_create_two_hand_pinch.png) (pinch pose), [REF-D10](../refs/diagrams/REF-D10_hand_postures.png) (poses and measurements), [REF-D12](../refs/diagrams/REF-D12_hand_roles.png) (what Phase 3 does with them), brief §6.

## 6. Risks
| Risk | Mitigation |
|---|---|
| The plugin's y axis is up, or not mirrored | Verify against the image in Task 2.6 Step 3 by drawing a dot at lm8 over your fingertip. |
| The plugin gives no z | The 2D fallback passes every view in REF-D10. Expect thinner margins for fists seen exactly palm-on; check them in `posture_extensions.csv`. |
| Real hands differ from the synthetic model | That's what session_02 and the margins check are for. Thresholds are Config values; Phase 5 tunes them with COBRA's hands. |
| The pinch ratio differs per person | ON/OFF are tunable; Phase 5 tunes them with COBRA's hands. |
| MediaPipe latency on the Mac | Measure the landmark update rate; keep only the hand model enabled. |

## 7. Definition of done
Gate G2 is green, `session_01.jsonl` and `session_02_postures.jsonl` are committed, and COBRA has signed off.
