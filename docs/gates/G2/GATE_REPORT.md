# Gate G2 report: Hand input

**Date:** 2026-12-16 · **Machine:** MacBook Pro M1 Pro · **TD build:** 2025.33230 · **SC version:** 3.14.1 (not used in Phase 2) · **Commit:** branch `phase-2-hand-input`, the commit that adds this report

**Status: CLOSED, signed off by COBRA on 2026-12-16. Phase 2 is complete.** Pose results are accepted as measured (DEC-25). Two checks stay open and are refined later (DEC-26): false pinches from fists (question 1) and TD fps in session_01 (question 2). PINCH_INDEX_EXT_MIN stays 0.45.

## Result
| Check (from the phase PRD §4) | Method / evidence file | Result | Notes |
|---|---|---|---|
| Unit tests | `.venv/bin/pytest -q` → `pytest.txt` | PASS for Phase 2 · 1 known-marginal SC failure | 168 passed, 1 failed, 1 skipped. The failure is `test_preset_switch_no_pop` (SC, Phase 1), the test G1 deviation 15 records as marginal; it ran while TD replayed unthrottled. Alone on a quiet machine it passed 3 of 3 (`pytest_no_pop_rerun.txt`). Phase 2's own tests: all pass. |
| Pinch reliability | live, session_01: 10 cued pinches per hand → `g2_scores.md`, `edges_session_01.txt` | PASS | 20/20 cues produce an `on` edge (`sims.txt`). The orange ring follows `pinch.active` (`test_overlay_rows_pinch_and_pose_colours`); it was not checked frame by frame live. |
| False pinches | live, session_01: 30 s of pointing, waving, plucking and fists | **OPEN (DEC-26)** | 7 `on` edges, all from fists. Question 1. |
| Pose reliability | live, session_02: 10 entries per pose per hand → `g2_scores.md` | **ACCEPTED (DEC-25)** | 50/60 entered within 300 ms of making the pose (median 100 ms, max 300 ms). See Measurements. |
| False poses | live, session_02: 60 s of plucking, drawing, hovering | **ACCEPTED (DEC-25)** | 4 OPEN `enter` edges in each run, all while hovering with flat, spread hands. |
| Real-hand margins | `posture_extensions.csv`, `posture_extensions_retest.csv` → `margins.md` | PASS with notes | Deliberate poses clear every C.7 enter threshold in 93–100 % of held frames. A hovering hand passes all four OPEN rules in 75–90 % of frames (DEC-25). No threshold change is proposed. |
| Identity | live, session_01: 5 crossings → `g2_scores.md`, `sims.txt` | PASS | Ids never swap. A hand that MediaPipe drops for longer than 150 ms during a crossing comes back with a new id; see Measurements. |
| Overlay | `td_overlay_chops_replay.png` (replay, final code) and `td_overlay_render.png` vs REF-V08 | PASS | Green bones, red joints, white index and thumb rings (orange when pinching), the palm ring in the pose colour. The id/pose labels are Text TOPs composited over the feed, so they are not in these overlay-only images; no camera frame is committed. |
| Performance | `perf.md` (from `g2_perf.py`), `td_replay/*_adapter_ms.csv` | **adapter PASS · fps OPEN (DEC-26)** | Adapter mean 0.67–0.96 ms per session pass (< 1 ms). TD fps 54.7 in session_01, 59.2 and 58.6 in the session_02 runs (≥ 55). Question 2. |
| Replay | `td_replay/*.tsv` (two TD passes per session, `g2_replay.py`) → `replay_check.txt` | PASS | Two TD passes per session give identical edges tables, and both equal the pure-Python replay of the same file: session_01 73 edges, session_02_postures 237, session_02_retest 146. |
| Evidence | `docs/gates/G2/`, `tests/fixtures/live/` | PASS | Listed at the end. |

## Measurements
- **Pinches** (session_01, `g2_scores.md`):
  - 20/20 cued pinches detected, 10 per hand. The `on` edges per hand id were LEFT {2: 9, 4: 2} and RIGHT {5: 10, 4: 1}. COBRA's timing drifted from the cue rhythm (−0.6 to +1.9 s), so cues are counted per block.
  - False pinches: 7 in the 30 s no-pinch block (t = 555.85 … 579.67), all from fists. Fists read index extension 0.33–0.73; cued pinches read 0.65–0.98 at their `on` edge.
- **Poses** (`g2_scores.md`, per the PRD: entered within 300 ms of *making* the pose):

  | | OPEN | FIST | HORNS |
  |---|---|---|---|
  | LEFT | 9/10 (retest) | 9/10 (retest) | 6/10 (retest) |
  | RIGHT | 9/10 (retest) | 7/10 (retest) | 10/10 (session_02_postures) |

  - Enter time after the pose is made: median 100 ms, max 300 ms (retest).
  - Of the 10 misses, 1 is late (LEFT FIST). The other 9 were already in the pose when the cue came. In 4 of them COBRA made the pose during the countdown. In 5 the hand stayed in view during "LOWER it out of view", so the lenient stay rule kept the pose. That is the rule working as designed.
  - session_02_postures used a "relax" cue between poses. A relaxed hand in view still passes the stay rules, so most OPEN cues there found the pose already on (OPEN 1/20). The retest changed the cue to "LOWER it out of view" and re-ran only the failing blocks (COBRA's request).
- **False poses:** 4 OPEN entries in each session_02 run, all in the hover block, from both hands at once. The hands were still, with extension 0.97–1.0, spread 31–46° and thumb out 0.64–0.69, which is a deliberate OPEN by every C.7 measure. Plucking and drawing produced none.
- **Margins** (`margins.md`, p5 of held frames):
  - OPEN: min finger extension 0.82–0.99 (≥ 0.92); spread 24.6–36.2° (≥ 25; the left hand's p5 sits at the line in the retest).
  - FIST: max extension p95 0.61–0.66 in the retest (≤ 0.60, the edge frames as the hand closes).
  - HORNS: index/pinky 0.78–0.98 (≥ 0.85).
- **Identity** (`sims.txt`):
  - At the defaults (HAND_LOST_MS 150, HAND_MATCH_MAX_DIST 0.15) no crossing swaps ids. The largest per-id jump is 0.15 W.
  - MediaPipe loses one hand for up to 0.18 s while the hands overlap, so each crossing gives that hand a new id (ids 5, 7 → 8 … 11).
  - Raising HAND_LOST_MS alone (to 300) changes nothing. Raising HAND_MATCH_MAX_DIST to 0.25 keeps two ids but **swaps** them in 4 of 5 crossings, which is worse (a held string would jump hands). The defaults stay.
- **Performance** (`perf.md`):
  - Adapter (read → HandInput → `hands` table → overlay → labels), measured in TD while it replayed the sessions: mean 0.80/0.81 ms (session_01), 0.82/0.85 (session_02_postures), 0.96/0.67 (session_02_retest; its first pass ran during the test suite's SC load, p99 7.9 ms). Two-hand frames in session_01 average 0.98–1.01 ms, one hand 0.68–0.69, none 0.34. Before the Script CHOP change the same replay measured 2.0 ms (two hands 2.4–2.7).
  - Profiled with two hands, outside a frame: parse 0.02 ms, HandInput.update 0.17, `hands` table 0.12, overlay 0.43, labels 0.02, total 0.76 ms.
  - TD fps during the live sessions (camera and MediaPipe on, one recorded line per TD frame): session_01 54.7 (7.1 % of frames slower than 1/55 s); session_02_postures 59.2 (1.0 %); session_02_retest 58.6 (0.9 %). session_01's slow frames come in spells: the countdown and first pinch (31–48 fps) and two crossings (34–38 fps). The rest of the run holds about 60.
- **Replay:** Two TD passes per session give identical edges tables, and both equal the pure-Python replay of the same file: session_01 73 edges, session_02_postures 237, session_02_retest 146.

## Deviations from the PRD
1. **The overlay instances are Script CHOPs, not table DATs** (`overlay/segments`, `overlay/discs`; `td_adapter.overlay_to_chops`, `cook_instances`). Formatting about 2000 cells a frame into tables cost 1.2 ms of the 1 ms budget. The CHOPs take the numpy columns directly, so the overlay costs 0.17 ms for those writes.
   - With no hands, a CHOP keeps one sample, so the overlay writes one instance at scale 0.
   - The CHOPs' callbacks import `airstrings` inside `onCook`, because they first cook at load, before `core/startup` puts `td/python` on `sys.path`.
2. **The overlay is instanced geometry fed by `td_adapter.overlay_rows`** (pure and tested), not a Script SOP.
   - Rings are drawn as 32 short segments.
   - The `joints` table is dropped; `hands_to_tables(states, hands_dat)` fills `hands` only.
   - TD holds only unit geometry: disc radius "0.5", ortho width "1", and the "/4" debug strip.
3. **`parse_hands` is tested against the plugin's own JSON**, plus one live sample with z present and y down (`tests/fixtures/mediapipe_hands_sample.json`).
4. **Record and replay controls:** `/project1/input` has a Hands page (Source live/replay, Replayfile, Record, Recordfile). Replay runs inside the `adapter` DAT, one recorded frame per TD frame with its recorded t, so it is deterministic.
5. **MediaPipe `Showoverlays` is off.** The plugin drew a second, unsmoothed skeleton.
6. **Added for the live sessions** in `/project1/debug`: `camera_view` (a foreground window with the feed and instructions below it, COBRA's request) and `g2_guide`.
   - `g2_guide` waits until COBRA's hands are in view, then counts down 3-2-1 before each block, like the Eldritch Shield QA driver (COBRA's request).
   - Also added: `g2_replay`, which runs the replay check in TD.
7. **session_02 is two recordings.** `session_02_postures` is the full protocol with a "relax" cue. `session_02_retest` re-ran only the failing blocks (LEFT OPEN, FIST, HORNS; RIGHT OPEN, FIST; the no-pose minute) with the cue "LOWER it out of view". RIGHT HORNS counts from the first run (10/10).
8. **`handgen.pinch_hand(center, scale, ratio, z)`** takes the target pinch ratio, not a closure.
9. **Speed is not the One Euro's dx.** HandInput low-passes |Δ filtered wrist| / max(dt, DT_MIN) at ONE_EURO_D_CUTOFF (Phase 2 ledger ruling). The textbook dx reads about 2× the true speed, and a raw-sample dx breaks the PRD's 0.02 lag test.

## Questions for COBRA
Answered 2026-12-16: close the gate now and refine questions 1–3 later (DEC-26). Nothing below changes Config yet.

1. **False pinches from fists (FAIL).** PINCH_INDEX_EXT_MIN 0.45 lets 7 fists through in session_01's no-pinch block. Replays at other values (`sims.txt`):

   | PINCH_INDEX_EXT_MIN | cued pinches | false pinches (session_01) | pinches during FIST cues (session_02 runs) |
   |---|---|---|---|
   | 0.45 (now) | 20/20 | 7 | 6 and 20 |
   | 0.60 (top of the tune range) | 20/20 | 5 | |
   | 0.70 | 20/20 | 1 | |
   | 0.75 | 20/20 | 0 | 0 and 5 |

   **Proposal:** raise it to 0.75 (tune range 0.60–0.85) as a new DEC. It is outside today's 0.40–0.60 range, so it needs your decision. 0.75 still lets 5 fist pinches through in the retest, so Phase 3's pose priority (a posed hand never pinches) remains the main guard. The alternative is to keep 0.45 and accept the false pinches until Phase 5 tuning.
2. **TD fps in session_01 (54.7, FAIL by 0.3 fps).** Both session_02 runs pass (59.2, 58.6), and the slow frames in session_01 come in spells, not steadily. That session also ran on the older, slower overlay (up to 2.7 ms a frame with two hands).
   - **Proposal:** a 60 s live run with both hands up on the final code, logged by `g2_perf.py`, as the fps evidence.
3. **Adapter time with two hands** is at the limit: about 1.0 ms in a frame against a 0.80 ms session mean.
   - **Proposal:** vectorise `overlay_rows` (0.25 ms of Python loops) before Phase 3 adds string drawing. Not needed for this gate.

## Evidence (docs/gates/G2/)
- **Scripts:**
  - `g2_guide.py`: the live session driver (TD).
  - `g2_replay.py`: the TD replay check.
  - `g2_report.py` → `g2_scores.md`: the scores against `session_*.steps.json`.
  - `g2_margins.py` → `margins.md`.
  - `g2_perf.py` → `perf.md`.
  - `g2_sims.py` → `sims.txt`.
  - `g2_replay_check.py` → `replay_check.txt`.
- **Logs and measurements:**
  - `edges_session_*.txt` (from `tools/replay_report.py`);
  - `posture_extensions.csv` and `posture_extensions_retest.csv`;
  - `td_replay/` (edges tables and adapter ms per frame, two passes per session);
  - `pytest.txt`.
- **Screenshots:** `td_overlay_render.png`, `td_overlay_chops_replay.png`.
- **Recordings** (`tests/fixtures/live/`): `session_01.jsonl`, `session_02_postures.jsonl`, `session_02_retest.jsonl`.

## Sign-off
- [x] COBRA has tried it and approves this gate. Signature / date: COBRA, 2026-12-16 ("We can refine it later let's close this first"; DEC-25, DEC-26)
