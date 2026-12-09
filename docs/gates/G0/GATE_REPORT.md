# Gate G0 report: Foundation

**Date:** 2026-12-09 · **Machine:** MacBook Pro M1 Pro · **TD build:** 099.2025.33230 · **SC version:** 3.13.0 (sc3-plugins 3.13.0) · **Commit:** 8ab7882 (branch `phase-0-foundation`; evidence re-run after the review fixes)

**Status: GREEN, signed off by COBRA on 2026-12-09. Phase 0 is complete.** OSC (TD) passes under DEC-22. Tracking passes at the PRD's settings when both hands are held in view (question 2). The MCP server stays localhost only (question 4).

## Result
| Check (from the phase PRD §4) | Method / evidence file | Result | Notes |
|---|---|---|---|
| Unit tests | `.venv/bin/pytest -q` → `pytest.txt` | PASS | 14 passed |
| Doctor | `.venv/bin/python tools/doctor.py` → `doctor.txt` | PASS | all 6 rows PASS. Run with TD's `io/osc_in` off, because the doctor needs port 7401. |
| Versions | `doctor.txt` + TD build via MCP `get_td_info` | PASS | TD 099.2025.33230 (≥ 2025.32460); SC 3.13.0; sc3-plugins 3.13.0; all eight classes resolve |
| OSC (Python) | `doctor.txt` | PASS | avg 0.13 ms, p95 0.20 ms, 0 / 50 lost |
| OSC (TD) | `debug/ping` × 20 → `td_measurements.md`, `td_rtt.png`, `td_rtt_pings.csv` | PASS (DEC-22) | 20 / 20 pongs, avg 16.65 ms = exactly one frame at 60 fps, within one frame + 5 ms (21.7 ms). |
| Tracking | `td_mediapipe_preview.png`, `td_measurements.md`, `td_tracking_variants.csv`, `td_rate_probe_variants.py`, `td_tracking_runs.csv` | PASS | Both hands tracked and landmarks drawn. 29.3 Hz at 1280×720 with overlays on, both hands steadily in view. Earlier runs with hands moving in and out read 21.8–22.8 Hz. See question 2. |
| TD performance | `td_perform.png`, `td_measurements.md` | PASS | 59.7 fps mean (min 55.0) at 1280×720 with MediaPipe on |
| Python path | reopen test via MCP, `td_measurements.md` | PASS (MCP) | After a reopen with the module and path cleared, `core/startup` re-imported `airstrings` 0.1.0. COBRA to check the textport line by eye. |
| Sign-off | COBRA | APPROVED | 2026-12-09 |

## Measurements
- OSC, Python ↔ sclang (doctor, 50 pings): avg 0.13 ms, p95 0.20 ms, 0 lost (`doctor.txt`). It was 0.06 / 0.11 ms with TD closed.
- OSC from TD (20 pings, 10 frames apart): 20 / 20 back. Round trip avg 16.65 ms, min 16.55, max 16.82, p95 16.72; one frame is 16.67 ms (`td_rtt_pings.csv`).
- Camera: the built-in FaceTime HD Camera delivers 30 fps at 1280×720 (60 requested). MediaPipe reports ~26 ms per result.
- Tracking rate over 10 s, PRD settings, re-run with both hands held steady: **29.3 Hz** (`td_tracking_variants.csv`). The first two runs read 22.8 Hz and 21.8 Hz, with both hands in only 73% and 34% of frames (`td_tracking_runs.csv`). Overlays off and 960×540 input each gave 29.9 Hz.
- TD: 59.7 fps mean, 55.0 min, 13.1 ms mean frame time, with MediaPipe on (run 2).
- NRT render: 1 s DWGPlucked2 pluck through a little JPverb, peak 1.04, all samples finite. The render graph holds `DWGPlucked2` and `JPverbRaw`, so both plugin files load and run (`doctor.txt`).

## Deviations from the PRD
1. **MediaPipe plugin v0.6.1** instead of "v0.5.x at time of writing". COBRA asked for the better one, and v0.6.1 is the latest release:
   - one hand model instead of two;
   - stale frames dropped and the target fps enforced;
   - the slowdown-to-1-fps bug fixed.
2. **`echo.scd` takes an optional reply port** (default 7401, as in Appendix B). pytest uses a free port, so the tests run while TD holds 7401; the doctor still tests the real 7401.
3. **The plugin toxes are not in git.** `MediaPipe.tox` is 187 MB, over GitHub's 100 MB limit. `td/toxes/README.md` gives the release URL and sha256.
4. **Plugin COMP settings the PRD doesn't mention:**
   - "Save Backup of External" is off on both plugin COMPs, so the .toe doesn't embed 187 MB; the .toe is 10 KB.
   - "Reload Custom/Built-In Parameters" is off. Otherwise every start reloads the tox defaults, which turn all 8 detectors back on.
   - `hand_tracking`'s Width/Height expressions read `parent().width`, which assumes a Container parent. `input` is a Base COMP as the PRD says, so they now read MediaPipe's resolution.
5. **`core/startup` also applies `Config`.** After the PRD's three lines, it sets MediaPipe's max hands and target fps and `hand_tracking`'s max hands from `Config.max_hands` / `Config.fps_target`. CLAUDE.md bans numbers typed into TD, and no later phase defines this flow.
6. **Typed values with no `Config` name:**
   - the OSC ports, 57120 and 7401 (Appendix B protocol constants);
   - `out_window`'s 1280×720 (PRD table).
7. **TD's incremental save.** Saving makes TD write `AirStrings.N.toe` beside the project. I save `td/AirStrings.toe` by explicit path through MCP and delete the copy. A manual Ctrl+S in TD lands in `AirStrings.N.toe`, which `git status` shows as untracked. Use Save As `td/AirStrings.toe` when a manual change should reach git.
8. **Install method.** This machine's IPv6 route to PyPI is dead and IPv4 downloads crawl (~25 KB/s per connection), so the venv was installed offline. The wheelhouse holds the exact wheels and hashes `pip` resolved. On a normal network, the PRD's `pip install` line works as written.
9. **The MCP web server listens on 127.0.0.1 only.** This is the `localaddress` parameter of `/mcp_webserver_base/mpc_webserver`; before the review it listened on every interface. See question 4.
10. **Added after sign-off at COBRA's request: a Camera switch.** No PRD asks for it. The `Camera` toggle on `/project1/input` (key C in the perform window) starts and stops MediaPipe's `webBrowser1/webrender1`, which holds the webcam. Off releases the camera; COBRA saw the light go out. `core/startup` sets it to `Config.camera_on_at_start` (false, Appendix C.1) on every open; COBRA saw the light stay off through a reload. While off, the Switch DAT `camera_gate` feeds `hand_tracking` the empty result in `no_hands`, because MediaPipe otherwise keeps the last hands it saw. Both are set from outside MediaPipe, since `MediaPipe.tox` is external and reloads on open. Evidence: `td_camera_off.png` (hand_tracking with the camera off: 0 points, both `hand_active` 0). The on-state frame is not kept because it shows COBRA (see question 3). MediaPipe's `video` output still holds its last frame while off.

## Questions for COBRA
1. **Decided: DEC-22 (COBRA, 2026-12-09).** OSC (TD) is limited by the frame, not the network. The OSC In DAT runs its callback when it cooks, once per frame, so every pong waits for the next frame: 16.65 ms against a 16.67 ms frame. The transport takes 0.06–0.20 ms, and TD → SC messages leave at once, so a pluck's sound is not delayed.
   - **Proposal:** "OSC (TD)" passes when all 20 pongs return and the average is ≤ one frame + 5 ms (≤ 21.7 ms at 60 fps). The < 5 ms limit stays on the doctor's transport row.
2. **Tracking: settled without changing the threshold.** (This proposal was never adopted. DEC-23 now names the OSC bundle-timestamp decision on the Phase 1 branch.) COBRA approved option (b). Three 10 s windows ran in one sitting (`td_tracking_variants.csv`, one row per TD frame):

   | Settings | Both hands in view | MediaPipe results | TD fps mean / min |
   |---|---|---|---|
   | 1280×720, overlays on (PRD) | 77% of frames | 29.3 Hz | 60.1 / 58 |
   | 1280×720, overlays off | 100% | 29.9 Hz | 60.1 / 59 |
   | 960×540, overlays on | 100% | 29.9 Hz | 60.4 / 59 |

   At the PRD's own settings, tracking runs at the camera's 30 fps once both hands stay in view. Neither variant helps, so nothing changes and the 25 Hz threshold stands.

   The earlier 22 Hz runs had hands entering and leaving the frame. Re-detecting a hand that was lost is slower than tracking one MediaPipe already has, which likely explains the gap; this is not proven.

   Phase 2 should expect the update rate to dip while hands come and go.
3. **`td_mediapipe_preview.png` shows you and the room.** It is committed on this local branch only. To remove it fully, commit 72a987f must be rewritten before `main` is created or anything is pushed; a follow-up commit would leave the original in history. Keep it, or replace it with a crop of the hands?
4. **Decided: (a), keep it as now, localhost only (COBRA, 2026-12-09).** The MCP server is part of the committed project. `/mcp_webserver_base` is embedded in `td/AirStrings.toe`; only its Python modules live outside, in the git-ignored `touchdesigner-mcp-td/`. Its web server runs Python sent in HTTP requests, with no password. Until the review it listened on every network interface, so any device on the local network could run code as you while the project was open. It now listens on 127.0.0.1 only, and MCP still works. Three things remain:
   - The server allows requests from any origin, so a web page in your browser may still reach it on 127.0.0.1. This is likely but not verified.
   - It runs whenever the project is open, performances included.
   - A fresh clone without `touchdesigner-mcp-td/` shows import errors on open.

   Options:
   - (a) keep it as now, localhost only;
   - (b) start the server only for dev sessions: its Active parameter follows an environment variable that is off by default;
   - (c) take it out of the committed .toe and import it each session.

   **Recommendation:** (b) before anything is performed or pushed. (a) is fine while developing.

   The optional MCP update (1.6.0 → 1.6.1) can wait until a tool needs it.

## How to try it
1. With TD closed: `.venv/bin/pytest -q` and `.venv/bin/python tools/doctor.py`. Every row should PASS.
2. Open `td/AirStrings.toe`. The textport (Alt+T) shows `airstrings 0.1.0`.
3. From the repo root, run `/Applications/SuperCollider.app/Contents/MacOS/sclang sc/tools/echo.scd`. Then click `/project1/debug/ping`: `debug/rtt` shows the round trip and `io/osc_log` logs the pong.
4. Hold your hands up. `/project1/input/MediaPipe` draws the landmarks.

## Sign-off
- [x] COBRA has tried it and approves this gate. Signature / date: COBRA, 2026-12-09
