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

**Tracking: 21.8–22.8 Hz, below the ≥ 25 Hz gate.** Both runs agree, whether one hand or two were in view. The camera gives 30 frames per second, and each MediaPipe result takes about 26 ms, so the plugin finishes about 3 frames in 4. This is raised under "Questions for COBRA". No setting was changed to chase the number.

The webcam-busy check still holds: with the camera busy, there would be no new results and the rate would read 0 Hz.

## Screenshots

- `td_mediapipe_preview.png`: MediaPipe's `video` output with overlays. Both hands are tracked with landmarks drawn (run 1, 5 s in). It shows COBRA and the room.
- `td_rtt.png`: `debug/rtt` after the 20 pings.
- `td_perform.png`: Perform CHOP values at the end of run 2 (fps 61.0, msec 12.82, dropped 0), drawn through a temporary Text TOP.
