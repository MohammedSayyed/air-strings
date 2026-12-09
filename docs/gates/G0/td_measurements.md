# G0: TouchDesigner measurements

Measured on 2026-12-09 on the primary machine (MacBook Pro M1 Pro), TouchDesigner 099.2025.33230, MediaPipe plugin v0.6.1, `td/AirStrings.toe`.

MediaPipe settings:
- Hand tracking only; the seven other models are off.
- Max hands 2 and target 60 fps; both come from `Config` and are applied by `core/startup`.
- Horizontal flip on; 1280×720.
- `hand_tracking`: Lock Handedness off.

## Python path (Task 0.4 step 2)

I removed `airstrings` from `sys.modules` and `td/python` from `sys.path`, saved, and reopened the .toe. After the reopen, `core/startup` had put `td/python` back on the path, and an MCP check read `sys.modules['airstrings'].__version__ == "0.1.0"`.

The textport line is `airstrings 0.1.0 (Debug - DAT:/project1/core/startup fn:onStart line:11)`. COBRA to confirm it by eye.

## OSC from TouchDesigner (Task 0.4 step 3)

With `sclang sc/tools/echo.scd` running, a script pressed `debug/ping` 20 times, 10 frames apart.

| | Value |
|---|---|
| Pongs received | 20 / 20 (20 rows in `io/osc_log`) |
| Round trip, average | 16.65 ms |
| Round trip, min / max | 16.55 / 16.82 ms |
| Round trip, p95 | 16.72 ms |
| One frame at 60 fps | 16.67 ms |
| Transport only (doctor: Python ↔ sclang, 50 pings) | avg 0.06 ms, p95 0.11 ms, 0 lost |

The TouchDesigner figure is exactly one frame. The OSC In DAT runs its callback when it cooks, once per frame, so every pong waits for the next frame, whatever the transport time. The send to SuperCollider leaves immediately, so this doesn't delay sound. This misses the gate's "avg < 5 ms" and is raised under "Questions for COBRA".

## Tracking rate and fps (Task 0.4 step 4)

The camera is the built-in FaceTime HD Camera. We ask for 1280×720 at 60 fps; it delivers 30 fps (`MediaPipe/realTime` `sourceFrameRate`).

A temporary probe measured each run (an Execute DAT running every frame; deleted afterwards). It started once both hands were active and ran for 10 s.

The "Raw MediaPipe results" row counts changes of MediaPipe's `hands` result DAT, which changes once per new result. Smoothing inside `hand_tracking` therefore can't inflate it.

| | Run 1 | Run 2 |
|---|---|---|
| Frames with both hands active | 424 / 578 (73%) | 203 / 593 (34%) |
| Raw MediaPipe results | 22.8 Hz | 21.8 Hz |
| `h1:wrist:x` changes | 22.9 Hz | 21.8 Hz |
| `h2:wrist:x` changes | 21.9 Hz | 11.1 Hz |
| TD fps, mean / min | 58.2 / 43.0 (see note) | 59.7 / 55.0 |
| TD frame time, mean | 12.4 ms | 13.1 ms |
| MediaPipe detect time, mean | 25.7 ms | 26.9 ms |

Note: run 1 saved the 1280×720 preview PNG inside its window, which caused the dip to 43 fps. Run 2 saved nothing inside its window.

**fps: PASS** (≥ 55).

**Tracking: 21.8–22.8 Hz, below the ≥ 25 Hz gate.** Both runs agree, whether one hand or two were in view. The camera gives 30 frames per second, so about 1 frame in 4 gets no result. MediaPipe reports about 26 ms per result, which is shorter than a 33 ms frame, so detection time alone doesn't explain the lost frames. They are lost elsewhere in the plugin's pipeline, and where is not yet established. This is raised under "Questions for COBRA". No setting was changed to chase the number.

Not exercised: a busy camera or a denied camera permission. MediaPipe would then produce no results. This probe starts only once both hands are active, so it would never start, and no tracking PASS could be recorded. On macOS the built-in camera can usually be shared between apps, so a denied permission is the likelier cause.

## Screenshots

- `td_mediapipe_preview.png`: MediaPipe's `video` output with overlays. Both hands are tracked with landmarks drawn (run 1, 5 s in). It shows COBRA and the room.
- `td_rtt.png`: `debug/rtt` after the 20 pings.
- `td_perform.png`: Perform CHOP values at the end of run 2 (fps 61.0, msec 12.82, dropped 0), drawn through a temporary Text TOP.

## Raw data

- `td_rate_probe.py`: the probe's source as it ran in run 2.
- `td_tracking_runs.csv`: the figures of both runs. Per-frame samples were not kept; a re-run should write them here.
- `td_rtt_pings.csv`: the 20 round trips from step 3.

## Tracking variants (question 2, option b, approved by COBRA)

A second probe (`td_rate_probe_variants.py`) ran three 10 s windows in one sitting, each starting once both hands were active. It restored 1280×720 with overlays on afterwards. `td_tracking_variants.csv` holds one row per TD frame.

| Settings | Both hands in view | MediaPipe results | Detect time | TD fps mean / min |
|---|---|---|---|---|
| 1280×720, overlays on (PRD) | 461 / 596 frames | 29.3 Hz | 29.4 ms | 60.1 / 58 |
| 1280×720, overlays off | 597 / 597 | 29.9 Hz | 28.6 ms | 60.1 / 59 |
| 960×540, overlays on | 599 / 599 | 29.9 Hz | 27.8 ms | 60.4 / 59 |

**Tracking: PASS at the PRD settings (29.3 Hz ≥ 25 Hz).** The 21.8–22.8 Hz of the first two runs came with hands moving in and out of view, which likely triggers MediaPipe's slower re-detection; that cause is not proven. Neither variant changes the result, so no setting changes.

Changing the resolution three times in a row aborted one page load inside MediaPipe's embedded browser. That left a runtime-only warning on `MediaPipe/webBrowser1/webrender1`. Tracking kept running (14 ms detect, 30 fps source), and the saved `.toe` is unchanged.
