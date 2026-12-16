# Air Strings: Master Project Brief

**Status:** Approved approach, ready for Phase 0 · **Owner:** COBRA · **Builder:** Claude Code (with the TouchDesigner MCP server) · **Brief version:** 2.0 (2026-12-09, pack rev 2: electric voice + expression gestures)

Read this whole file before any phase. Each phase PRD (`01_…` to `06_…`) assumes you know everything here. Values in this brief are the defaults. The single source of truth for numbers is `td/python/airstrings/config.py` (TouchDesigner side) and `sc/engine/presets.scd` (sound side). Appendix C lists every one of them.

> **What changed in rev 2.** The voice is now **electric guitar B (amp per string)**, picked by COBRA after the electric audition (DEC-03). The instrument gains three **expression poses** for the free hand: open palm = growl, fist = whammy, horns = tempo-locked wobble (DEC-13 to DEC-15). The acoustic presets leave scope (DEC-12). Phase 1 thresholds were re-measured on the reference engine ([REF-A06](../refs/analysis/REF-A06_electric_B_calibration.png)). Two v1 bugs are fixed: the limiter's 20 ms delay (DEC-19) and voices that never freed themselves (DEC-20).

---

## 1. What we are building

Air Strings is a hand-tracked instrument that recreates and improves on a reel by *sonicdeadhorse* (analysed in Appendix A). You stand in front of a webcam and play strings that exist only on screen:

- **Draw a string:** pinch with both hands, pull them apart and let go. A glowing string stays in the air between the two points.
- **Pitch from length:** each string's note comes from its length. Halving the length raises it an octave, and every note snaps to the scale C · D · E♭ · G · A♭. A full-width string is E♭2, already a drop-tuned metal register.
- **Pluck:** a fingertip catches the string, which mutes it. The string bends round the finger, and when pulled past a point it snaps: note plus glow, vibration and sparks. Pull harder and the amp is driven harder. Where along the string you catch it changes the tone.
- **Re-tune:** pinch an end of a string and drag it. The note steps up or down the scale while it rings.
- **Strum:** sweep across several strings and each one sounds in turn. Every string has its own amp, so chords stay clear.
- **Build a web:** strings persist, so you can fill the air with a dozen or more.
- **Make it growl (new):** the free hand takes a pose.
  - **Open palm, fingers spread:** growl. Raise or lower the hand to sweep the vowel u → o → a → e → i ("wah → yoi").
  - **Fist:** whammy bar. Push down to dive every ringing string (up to an octave), lift slightly to pull up, open the hand to spring back.
  - **Horns (index + pinky up):** wobble. The growl wubs on the engine's beat clock (150 BPM by default); hand height picks 1/4, 1/8, 1/8 triplets or 1/16.

The sound: a steel string through a pickup into a high-gain amp per string, a cab and a small room, with a growl and wobble stage inspired by dubstep, brostep and metalstep. The look is the reel's: a mirrored webcam view with a green and red hand skeleton, white strings with end caps and a small ruler, coloured glow, a lens-shaped vibration and falling sparks. Expression adds string sag on a dive and glow that pulses with the wub. See §6 and Phase 4.

## 2. Why, and what success looks like

COBRA wants an **actual instrument with soul and personality**, not a visual effect that happens to beep, voiced on the electric side with the energy of dubstep, brostep and metalstep. Concretely:

1. **It sounds like a real electric guitar that can growl.** A physical string model goes through a pickup, its own amp, a cab and a room. Picking position, force and finger contact all audibly change the sound: soft plucks clean up, hard plucks bite. Chords and strums stay clear. Chugs stop dead when you mute. The growl and wobble are part of the guitar, not a canned synth preset.
2. **It responds like an instrument.** Notes land when the string snaps, never late or crackling. The whammy and growl follow the hand with no zipper noise, and the wobble never drifts off the beat. Audio runs in its own real-time process, so visual load can't glitch it.
3. **It looks like the reel**, at a steady 60 fps, and the light moves with the sound.
4. **It can be performed.** It starts with one action and survives a 15-minute session. Every move in the reel, and every move on the metalstep checklist (Phase 5), can be repeated on demand.

**Anti-goals** (this counts as failure even if everything "works"):
- Sound that is thin, fizzy or uniform, the "makeshift visual effect" feel.
- Chords that smear into mush, which is what one shared amp does (A in the audition).
- A wobble that drifts off the beat, clicks when it changes rate, or ducks the level.
- Audio that clicks, drops out or lags behind the visual snap.
- Gestures that fire by accident: phantom strings, plucks while drawing, or a growl or whammy firing while you're just plucking or hovering.
- A TouchDesigner network nobody can reason about. Logic belongs in the tested Python core (DEC-05).

**Non-goals for v1:** multi-person play; 3D or depth strings; MIDI output to DAWs (a nice later addition, since the event stream makes it easy); saving and loading webs; mobile; a backing beat or metronome sound (the beat clock drives only the wobble and the visuals); the acoustic voices from the first audition (DEC-12).

## 3. Platform and versions (pinned)

| Thing | Version / setting | Notes |
|---|---|---|
| TouchDesigner | **2025 Official, build 2025.32460 or newer** | POPs (Particle POP) available. Python 3.11. |
| MediaPipe plugin | torinmb/mediapipe-touchdesigner, **latest release.zip** (v0.5.x at time of writing) | Hand tracking only, 2 hands, camera flip ON. Phase 2 records whether it gives z (depth) per landmark. |
| SuperCollider | **3.14.1** (universal macOS build) | DEC-24: 3.13's scsynth starves its own command thread on macOS. The doctor requires 3.14.1 or a later 3.14.x. |
| sc3-plugins | **3.13.0** (universal macOS build; works with SC 3.14, plugin interface unchanged) | Needed for `DWGPlucked2` and `JPverb`. Everything else the voice uses (`BHiPass4`, `BPeakEQ`, `BBandPass`, `DetectSilence`, `RandID`) is core SC. On macOS remove quarantine (Phase 0). |
| Python for tools/tests | 3.11 in `.venv` | `airstrings` core uses **stdlib + numpy only** (both ship with TD). |
| Primary machine | MacBook Pro M1 Pro, 16 GB | Secondary: Asus TUF A15 (RTX 3050), Windows. |
| Camera | 1280×720, **60 fps if the webcam supports it**, else 30 | 60 fps cuts about 15 ms of latency. |

## 4. Architecture

![Architecture](../refs/diagrams/REF-D01_architecture.png)

- **TouchDesigner** owns the camera, tracking, all instrument logic and all visuals.
- **The `airstrings` Python package** (`td/python/airstrings/`) is the brain. It is pure Python with no TD imports and deterministic (time is passed in), and it is unit-tested with pytest outside TD. TD calls it once per frame through a thin adapter (`td_adapter.py`).
- **SuperCollider** is the voice. It runs headless as a separate process and receives `/as/*` OSC messages. One synth per pluck renders string → pickup → that string's own amp → mute gate. One FX synth renders cab → growl/wobble → room → limiter. Each string tracks its live voice so it can choke, mute or re-tune it. A control bus carries the whammy bend to every voice.
- **OSC** over localhost UDP: TD → SC on port **57120**, SC → TD on port **7401**. Protocol v1 is in Appendix B. TD re-sends all strings and the expression state whenever SC announces `/as/ready`, so either side can restart. SC streams `/as/fx_state` at 60 Hz so the glow can follow what you hear.

**Per-frame flow (TD, about 60 Hz):** MediaPipe landmarks → `td_adapter.read_hands()` → `RawHand`s (frame-width units) → `HandInput.update(raw, t)` (stable ids, smoothing, pinch, pose) → `HandState`s → `InteractionEngine.update(hand_states, t)` (roles, strings, plucks, expression) → `FrameResult(events, render_state)` → events go to OSC (`osc_protocol.events_to_osc`) and render_state goes to TD tables that drive the render network.

### 4.1 Coordinates (used everywhere)
- Unit = **frame widths**: x ∈ [0, 1] left→right, y ∈ [0, H/W] top→bottom (y down), in the **mirrored** image as displayed. A 16:9 frame has y ∈ [0, 0.5625].
- Landmark z (depth, when the tracker gives it) is in the same units, negative toward the camera, origin at the wrist. If the tracker gives no z, it is 0 and the pose detector uses its 2D fallback (Phase 2).
- String length L = |B − A| in frame widths. Pixel sizes in this pack are given at 1280×720 and **scale with frame width**.

### 4.2 Repository layout (target)

```
air-strings/
├── CLAUDE.md                      # working rules (from this pack)
├── docs/prd/                      # this brief, phase PRDs, appendices
├── docs/refs/                     # reference images, diagrams, audition audio
├── docs/gates/G0 … G5/            # gate evidence (logs, screenshots, GATE_REPORT.md)
├── td/AirStrings.toe              # the TouchDesigner project
├── td/toxes/                      # MediaPipe plugin toxes + our own components
├── td/python/airstrings/          # pure-Python core (see §7)
├── sc/engine/                     # main.scd, config.scd, synthdefs.scd, presets.scd, voices.scd, osc_api.scd
├── sc/tests/                      # NRT render scripts used by pytest
├── tests/                         # pytest: core logic, SC render metrics, OSC API
├── tests/fixtures/                # synthetic + scripted hand sequences, test phrases, golden OSC logs
├── tools/                         # doctor.py, osc_ping.py, osc_monitor.py, osc_phrase.py, audio_metrics.py
└── reference/                     # spike code and fixtures from the design phase (read-only)
```

## 5. Verified behaviour spec

B1–B5 and B7 come from measuring the reel (Appendix A) and define "like the reel". B6 is deliberately not the reel's sound (DEC-03). B8–B10 are ours.

| # | Behaviour | Spec |
|---|---|---|
| B1 | Create | Two-hand pinch shows a dashed preview between the pinch points; releasing either pinch places the string. **Creation is silent.** ([REF-V01](../refs/video/REF-V01_create_two_hand_pinch.png)) |
| B2 | Pitch rule | `midi = 38.97 + 12·log2(1/L)`, then snap to the nearest of C D E♭ G A♭ (steps 0-2-3-7-8), clamp E♭2 (39) … A♭6 (92). 10 of 12 measured strings match exactly. The other two sit on a note boundary. ([REF-D05](../refs/diagrams/REF-D05_pitch_rule.png)) |
| B3 | Pluck | Catch → bend → snap. Contact **mutes** the ringing note: ≥ 40 dB down within 60 ms, and tight enough for metal chugs. The string follows the fingertip in a V. Past the threshold it snaps: note + sparks + glow. A soft slip-off is about 13 dB quieter and cleaner than a full pull (the amp responds to force). ([REF-V03](../refs/video/REF-V03_pluck_catch_bend_snap.png)) |
| B4 | Re-tune | Pinch an endpoint and drag it. The other end stays anchored. The note **steps** through the scale while ringing: no glide (transitions under 40 ms) and no re-attack. ([REF-V04](../refs/video/REF-V04_retune_drag_endpoint.png)) |
| B5 | Strum | Crossing several strings plucks each one in crossing order. Each string keeps its own amp, so a strum equals the sum of its notes. ([REF-V10](../refs/video/REF-V10_strum.png), [REF-A05](../refs/analysis/REF-A05_electric_audition_spectrograms.png)) |
| B6 | Sound | **Electric B:** steel string (T60 5.5 s at C4) → pickup → its own high-gain amp → cab → growl/wobble → small room (mix 0.10) → limiter. Each voice is mono, panned by screen x. Integrated loudness −18 LUFS on the reference phrase; true peak ≤ −1 dBTP. ([REF-D06](../refs/diagrams/REF-D06_sound_engine_flow.png), audio in `docs/refs/audio/`) |
| B7 | Look | Webcam + skeleton ([REF-V08](../refs/video/REF-V08_hand_overlay_style.png)); string anatomy ([REF-V02](../refs/video/REF-V02_string_anatomy_annotated.png)); lens vibration + glow ([REF-V05](../refs/video/REF-V05_vibration_lens_glow.png)); sparks ([REF-V06](../refs/video/REF-V06_sparks.png)); palette magenta / cyan / yellow-green that changes per pluck, not per note ([REF-V09](../refs/video/REF-V09_glow_palette.png)); many strings ([REF-V07](../refs/video/REF-V07_web_of_strings.png)). |
| B8 | Growl | Open palm (fingers spread, held still 100 ms) → growl depth 1; palm height sets the vowel w (top = "i"). The growl keeps the level within ±2 LU of the plain guitar on average. Leaving the pose turns it off. ([REF-D10](../refs/diagrams/REF-D10_hand_postures.png), [REF-D11](../refs/diagrams/REF-D11_expression_mappings.png)) |
| B9 | Whammy | Fist → bend every ringing string and every new pluck by −48 semitones per frame width moved down from where the fist closed (dead zone ±0.008 W), clamped to −12 … +2 st. Opening the hand, or losing it, springs back to 0. |
| B10 | Wobble | Horns → the growl vowel follows a beat-locked LFO: `w = tri(beat × div)^1.5`, 0 on every beat. Palm height picks div 1/2/3/4 (1/4, 1/8, 1/8T, 1/16). A new rate starts on the next beat. Tempo 150 BPM by default; `[` and `]` change it by 5 within 60–200. |

**Not in the reel, added by us** (calls listed in §10): deleting strings, clearing all, a string limit, selectable presets, the electric voice and its room, and the expression poses.

## 6. Interaction model (normative)

![Interaction modes](../refs/diagrams/REF-D02_interaction_modes.png)
![Hand roles](../refs/diagrams/REF-D12_hand_roles.png)
![Pluck machine](../refs/diagrams/REF-D03_pluck_state_machine.png)
![Geometry](../refs/diagrams/REF-D09_string_geometry.png)

- **Pinch** = (thumb tip–index tip distance) ÷ (wrist–middle-MCP distance) < `PINCH_ON_RATIO` (0.25). It turns off above `PINCH_OFF_RATIO` (0.40) and must hold for `PINCH_MIN_FRAMES` (2) to switch. The pinch point is the midpoint of the two tips. **New:** a pinch can only start while the index finger's extension is ≥ `PINCH_INDEX_EXT_MIN` (0.45), so a fist is never read as a pinch.
- **Poses** (Phase 2, [REF-D10](../refs/diagrams/REF-D10_hand_postures.png)): OPEN, FIST and HORNS are recognised from finger extension (3D when the tracker gives z, otherwise a 2D fallback). Each pose is strict to enter (`POSTURE_ENTER_S` = 0.10 s held, wrist ≤ `POSTURE_STILL_SPEED` = 1.0 W/s) and lenient to stay; it ends after `POSTURE_EXIT_S` = 0.10 s out of the pose. A relaxed, hovering hand never enters a pose.
- **Per-hand roles** ([REF-D12](../refs/diagrams/REF-D12_hand_roles.png)): FREE, PINCH_FREE, GRAB, GROWL, WHAMMY, WOBBLE, HOLD.
  - A FREE hand becomes GROWL, WHAMMY or WOBBLE when it enters OPEN, FIST or HORNS. If the other hand already holds that role, it becomes HOLD, which does nothing until it leaves the pose.
  - Pinching hands ignore poses, and posed hands ignore pinches.
  - Leaving a pose returns the hand to FREE, with its pluck machines in COOLDOWN.
  - A stale hand keeps its role. A dropped hand resets its expression: bend 0, growl off, wobble off.
- **Pluckers** = the index fingertip (landmark 8) of each **FREE** hand.
- **Modes:** IDLE / PREVIEW / GRAB exactly as in REF-D02. Pluckers keep working in IDLE and GRAB.
- **Pluck machine:** one per (string × plucker) exactly as REF-D03.
  - **Force:**
    - catch–release: `clamp(0.65·δ/RELEASE_DISPLACEMENT + 0.35·min(v⊥/FORCE_SPEED_REF, 1), 0.05, 1)`
    - fast cross: `clamp(min(v⊥/FORCE_SPEED_REF, 1)^0.8, 0.08, 1)`
  - **pos** = s at release.
  - **pan** = `clamp((x − 0.5)·2·PAN_WIDTH, −1, 1)`.
- **Expression mapping** ([REF-D11](../refs/diagrams/REF-D11_expression_mappings.png)), where palm y is the mean y of landmarks 0, 5, 9, 13, 17:
  - **Growl:** w = `clamp((GROWL_Y_LOW − y) / (GROWL_Y_LOW − GROWL_Y_HIGH), 0, 1)`, with Y_HIGH 0.10 and Y_LOW 0.46. Depth is 1 while GROWL or WOBBLE is held.
  - **Whammy:** bend = `−WHAMMY_ST_PER_W · (Δy ∓ WHAMMY_DEADZONE_W)` beyond the dead zone, clamped to −12 … +2. WHAMMY_ST_PER_W is 48 and Δy is the move since the fist closed.
  - **Wobble:** div comes from four equal height zones between 0.10 and 0.46 (top = 4) with ±0.015 W hysteresis.
- **Delete** (DEC-06): release a grabbed endpoint with L < `L_MIN` (0.04), i.e. drag one end onto the other. Keyboard **C** clears all; **Z** deletes the newest string; **[** and **]** change the tempo.
- **Limit:** `MAX_STRINGS` = 24. Past the limit, creation is refused and the preview flashes red.

## 7. The `airstrings` core: modules and contracts

| Module | Responsibility | Key public names (exact) |
|---|---|---|
| `config.py` | All tunables, one frozen dataclass | `Config` (fields = Appendix C names, lower-case), `DEFAULT = Config()` |
| `geometry.py` | Segment maths | `seg_frame(a, b) -> SegFrame(u, n, length)`, `project(p, a, b) -> tuple[float, float]` (s, d), `crossing(p0, p1, a, b) -> float \| None` (s at crossing) |
| `pitch.py` | Length → note | `length_to_midi(length, ref_midi_full_width) -> float`, `ScaleQuantizer(steps, root, midi_min, midi_max, hysteresis_st)` with `.nearest(m) -> int` and `.step(prev_note, m_cont) -> int` |
| `filters.py` | Smoothing | `OneEuro(min_cutoff, beta, d_cutoff)` callable `(t, x) -> float`; `PointFilter2D` (also used for z) |
| `hands.py` | Hands, pinch | `RawHand(label, score, landmarks)` with landmarks shape **(21, 3)**, `HandState(id, t, landmarks, stale, pinch, posture, index_tip, thumb_tip, palm, speed, label)`, `HandInput(config).update(raw, t) -> list[HandState]`, `PinchDetector(config).update(hand_id, landmarks, stale, t) -> PinchState(active, point, ratio, edge)` |
| `postures.py` | Hand poses | `Posture` (NONE, OPEN, FIST, HORNS), `finger_extension(lm, finger, mode) -> float`, `thumb_out(lm)`, `palm_area(lm)`, `spread_deg(lm)`, `raw_enter(lm, mode, config) -> Posture`, `raw_stay(posture, lm, mode, config) -> bool`, `PostureDetector(config).update(hand_id, lm, stale, speed, t) -> PostureState(posture, edge, since)` |
| `recording.py` | Record and replay | `HandRecorder(path)`, `HandReplay(path).frames()` (JSONL, landmarks [x, y, z]) |
| `strings.py` | String store | `AirString(id, a, b, note, midi_cont, color_index, created_t, last_pan_sent)`, `StringField(max_strings)` with `.add/.remove/.get/.all/.newest/.nearest_endpoint(p, radius, exclude)` |
| `plucking.py` | Pluck machines | `PluckEngine.update(strings, pluckers, t) -> list[Event]`, `.cooldown_hand(hand_id, t)` |
| `expression.py` | Growl, whammy, wobble, tempo | `ExpressionState(growl_depth, growl_w, bend_st, wobble_on, wobble_div, tempo_bpm)`, `ExpressionEngine(config)` with `.update(posed: dict[Role, HandState \| None], t) -> tuple[ExpressionState, list[Event]]`, `.handle_key(key) -> list[Event]`, `.resync_events() -> list[Event]` |
| `interaction.py` | Roles, modes, orchestration | `Role` (FREE, PINCH_FREE, GRAB, GROWL, WHAMMY, WOBBLE, HOLD), `InteractionEngine(config).update(hands, t) -> FrameResult(events, render_state)`; `.handle_key(key) -> list[Event]`; `.resync_events() -> list[Event]` |
| `events.py` | Event types (frozen dataclasses) | `StringCreated, StringMoved, StringRetuned, StringDeleted, AllCleared, StringMuted, StringPlucked, PreviewChanged, PreviewCleared, CreateRefused, RoleChanged, GrowlChanged, BendChanged, WobbleChanged, TempoChanged` |
| `osc_protocol.py` | Events → OSC | `PROTOCOL_VERSION = 2`, `events_to_osc(events, strings_state) -> list[tuple[str, list]]` |
| `render_state.py` | What to draw | `RenderState` (string rows, bends, sag, vibrations, spark bursts, hands with roles, expression); `Vibration` integrator; `halo_gain(depth, w_eff, config)` |
| `td_adapter.py` | **Only** TD-touching file (thin, untested) | `read_hands(source_op) -> list[RawHand]` (live or replay), `hands_to_tables(states, dat)`, `write_tables(render_state, dats)`, `send_osc(oscout, messages)`, `read_fx_state(chop) -> tuple[float, float, float, float] \| None` |
| `supervisor.py`, `scales.py` | Engine auto-start; scale options (Phase 5) | `EngineSupervisor`, `SCALES` |

Rules: no wall-clock reads inside the core (`t` is always an argument); no TD imports outside `td_adapter.py`; every public function is unit-tested.

## 8. Sound engine summary

![Sound engine](../refs/diagrams/REF-D06_sound_engine_flow.png)

- **Voice** (one synth per pluck, `\as_voice_<preset>`):
  - An excitation burst (1.5 ms; force sets level and brightness) drives a `DWGPlucked2` steel string. T60 is 5.5 s at C4, scaled by (261.63/f)^0.4; c3 is 8. A hard pluck starts slightly sharp, then settles.
  - The signal then goes through the pickup (RLPF 3.2 kHz, HPF 60) and **its own amp**: tight HPF 110, +6 dB at 800 Hz, `tanh` at drive(force), presence, then a second `tanh`.
  - Next comes a **gate envelope after the amp** (mute 35 ms, choke 8 ms), then Pan2. The voice frees itself when the string falls below −100 dBFS for 0.25 s.
  - Pitch = `freq` (25 ms lag) × the whammy bend from a control bus (40 ms lag).
- **FX** (one synth, `\as_fx_<preset>`):
  - The voice bus goes through the cab (HPF 75, +4 dB at 110, −5 dB at 420, +3 dB at 2.6 kHz, low-pass 5.2/7.5 kHz).
  - Then the **growl**: three formants for u·o·a·e·i plus a wah at 350 Hz × 2^(2.6w), then `tanh` and +5 dB makeup, mixed by depth.
  - The vowel w comes from `/as/growl`, or from the **beat-locked wobble LFO** while wobbling.
  - Last come the room (JPverb, mix 0.10) and the limiter (−1.5 dBFS ceiling, **2 ms lookahead = 4 ms delay**).
- **Presets** (`sc/engine/presets.scd`; audio in `docs/refs/audio/`):
  - `electric_B_per_string`: the **default** (DEC-03).
  - `electric_A_one_amp`: one shared amp on the bus. Its chords smear and its mutes are loose; kept for comparison.
  - `electric_C_brostep`: amp per string, more drive, a sub under low notes, a metallic comb and a stronger formant.
- **Hard-won rules from the spikes** (all verified; details in Phase 1 §8):
  1. `DWGPlucked2`'s `freq` input **must be control-rate**. Audio-rate corrupts everything downstream (about a 65× level blow-up).
  2. The UGen frees its synth when `gate` goes to 0, and a synth created with no excitation frees itself at once. But **an excited voice never ends on its own while gate = 1** (48 voices were still alive 40 s later). Hence `DetectSilence` on the string (DEC-20).
  3. **One shared amp smears chords.** A strum through one amp differs from the sum of its notes by +2 dB (pure intermodulation); with an amp per string the difference is −139 dB. Keep the amp in the voice (DEC-03).
  4. **The amp's gain stretches a mute.** Gating only the string left a low note just 8 dB down after 60 ms. Gating after the amp gives ≥ 41 dB by 40 ms (DEC-18).
  5. **`Limiter` delays its output by twice its lookahead.** 10 ms cost 20 ms of latency; use 2 ms (DEC-19).
  6. JPverb's wet output is about unity gain, so the room mix maps directly to the direct-to-reverb ratio.

## 9. Phases and gates

![Roadmap](../refs/diagrams/REF-D07_phase_roadmap.png)

| Phase | PRD | Delivers | Gate (summary) |
|---|---|---|---|
| 0 | `01_PHASE_0_FOUNDATION.md` | repo, versions, doctor, TD skeleton, OSC round trip | doctor all green; OSC ping < 5 ms; tracking visible at ≥ 25 Hz; TD ≥ 55 fps |
| 1 | `02_PHASE_1_SOUND_ENGINE.md` | SC electric engine: voices with amps, FX with growl/wobble/whammy, OSC API, presets | NRT metrics pass (pitch, mute, chugs, transients, loudness, sustain, dynamics, chord clarity, whammy, growl, wobble); API tests; CPU; voices free; listening sign-off |
| 2 | `03_PHASE_2_HAND_INPUT.md` | adapter, filters, stable hand ids, pinch, **poses**, debug overlay | pytest pass; 20/20 pinches; 60/60 poses; 0 false pinches or poses in 60 s; overlay matches REF-V08 |
| 3 | `04_PHASE_3_STRING_LOGIC.md` | create / grab / re-tune / delete / pluck / strum + **expression roles** → OSC | scenario tests + golden OSC log; live session plays correctly |
| 4 | `05_PHASE_4_VISUALS.md` | strings, ruler, bend, vibration, glow, sparks, skeleton, **sag, wub glow, role rings** | reference checklist incl. REF-D13; 60 fps at 720p with 24 strings |
| 5 | `06_PHASE_5_INTEGRATION_AND_FEEL.md` | auto-start, resync, controls, latency, recording, tuning | latency budget; 15-min soak; reel + metalstep checklists; COBRA sign-off |

Phases 1 and 2 can run in parallel after G0. **A phase is done only when its gate report is green and COBRA has signed it off** (`docs/gates/GN/GATE_REPORT.md`).

## 10. Decisions log

| ID | Decision | By | Status |
|---|---|---|---|
| DEC-01 | Sound engine = SuperCollider beside TD, driven over OSC (glitch-free audio thread, low latency, richest sound toolbox). | COBRA | Final |
| DEC-02 | String model = `DWGPlucked2` waveguide (sc3-plugins), one synth per pluck, then pickup → amp per string → gate; FX = cab → growl → room (JPverb) → limiter. | Claude (verified in two spikes) | Final unless G1 fails |
| DEC-03 | **Default voice = `electric_B_per_string`** (steel string, amp per string). A (one amp) and C (brostep) ship as presets. | COBRA, after the electric audition (2026-12-09) | **Final** ("for now": switching the default is one config value) |
| DEC-04 | Pitch rule and scale as measured from the reel; root, scale and reference are configurable. | Claude | Final |
| DEC-05 | Instrument logic lives in the pure-Python `airstrings` package, unit-tested outside TD; TD networks stay thin. | Claude | Final |
| DEC-06 | Delete = drag an end onto the other end (L < L_MIN) and release; **C** clears all; **Z** deletes the newest. Not in the reel. | Claude | Proposed, COBRA may change |
| DEC-07 | Glow colour cycles through the palette per pluck (the reel shows no note mapping). Expression changes sag, halo width and intensity, never the hue. | Claude | Proposed |
| DEC-08 | Pin SC 3.13.0 + sc3-plugins 3.13.0 (known-compatible universal builds). | Claude | Superseded by DEC-24 (SC 3.14.1; sc3-plugins stay 3.13.0) |
| DEC-09 | Webcam at 1280×720, 60 fps if supported. | Claude | Final |
| DEC-10 | Pluckers = index fingertips of FREE hands; thumbs never pluck; posed and pinching hands never pluck. | Claude (from the reel) | Final |
| DEC-11 | Visual vibration runs at 8–14 Hz (readable), not audio frequency; amplitude and decay come from the pluck. | Claude | Final |
| DEC-12 | The four acoustic presets (clip_reference, koto, nylon_guitar, harp) leave scope. Their spike stays in `reference/legacy_acoustic/` so they can come back as presets later. | Claude (COBRA moved to electric) | Proposed |
| DEC-13 | Expression poses: **open palm (spread) = growl** (height = vowel), **fist = whammy** (move down = dive), **horns = wobble** (height = rate). Posed hands don't pluck or pinch. | Claude, from COBRA's "a guitar that growls" pick | Proposed, COBRA may change |
| DEC-14 | Wobble is locked to an engine beat clock (default 150 BPM, `[` / `]` ±5, 60–200). A new rate starts on the next beat. The LFO is 0 on every beat. | Claude | Proposed |
| DEC-15 | Whammy is global (every ringing string and new plucks, like a real bar): −48 st per frame width, −12 … +2 st, spring-back on release or hand loss. | Claude | Proposed |
| DEC-16 | Picking dynamics: force drives each string's amp. Force ≥ 0.85 = the approved tone; softer plucks clean up (13 dB quieter at force 0.1, measured). | Claude (measured) | Proposed |
| DEC-17 | Growl makeup +5 dB. In the approved audition the growl ran about 5 LU under the plain guitar and the wobble section 10 LU under the riff; now the growl averages −0.1 LU vs bypass. Live take: growl +0.4 LU vs plain playing. | Claude (measured); confirmed by COBRA, 2026-12-09 (G1) | Final |
| DEC-18 | The mute/choke gate sits after the amp (35 ms / 8 ms). Without it, a high-gain mute takes far longer than 60 ms. | Claude (measured) | Final |
| DEC-19 | Limiter lookahead 2 ms (4 ms delay) instead of v1's 10 ms (20 ms delay, which alone would have broken the latency budget). | Claude (measured) | Final |
| DEC-20 | Voices free themselves (`DetectSilence`, −100 dBFS for 0.25 s); measured lifetimes 3.8 s (A♭6) to 12 s (E♭2). | Claude (measured) | Final |
| DEC-21 | Register unchanged: the reel's rule already puts a full-width string at E♭2, a drop-tuned metal register. | Claude | Proposed |
| DEC-22 | G0 "OSC (TD)" passes when all pings return and the average round trip is ≤ one frame + 5 ms (≤ 21.7 ms at 60 fps). TD runs OSC In DAT callbacks once per frame, so the TD figure is frame-bound (measured 16.65 ms = one frame); the < 5 ms transport limit stays on the doctor row (measured 0.06–0.20 ms). | COBRA | Final |
| DEC-23 | TD → SC messages go in OSC bundles stamped send time + `OSC_LATENCY_MS` (30 ms), and the engine plays each at its stamp (protocol v2). Unstamped, scsynth's command path added 11 ms typical and up to 0.6 s under load, which smeared plucks and merged chugs (G1 timing diagnosis). Stamped, the typical event lands exactly. Stalls longer than the latency (0.07–0.76 s at load average 17–27) still land late, so G1 checks live timing on a quiet machine: one TouchDesigner, the repo's `out/` excluded from Spotlight, nothing heavy in the background (COBRA chose this over a longer latency). | COBRA | Final |
| DEC-24 | SuperCollider **3.14.1** instead of 3.13.0; sc3-plugins stay 3.13.0. On macOS, 3.13.0's scsynth puts its UDP command and reply threads at priority 0 (`asioFunction` → `nova::thread_set_priority`; confirmed with `taskinfo`, G1 `scsynth_threads.txt`), so any busy app delayed commands by 12 ms to 1.8 s, and G1's live timing passed 2 of 5 on a quiet machine. 3.14.1 keeps the default priority: 5 of 5, no late bundles. Its UGen initialization fixes (`EnvGen`, `IEnvGen`, `Phasor`) shift the renders slightly: 25 of 50 metrics move more than 0.03 from `calibration.json` (loudness ±0.13 LU, decays and mute drops up to +2.6 dB), and every G1 threshold still passes. | COBRA | Final |
| DEC-25 | G2 pose results accepted as measured (2026-12-16), below the PRD's 60/60 and 0 false poses: 50/60 poses entered within 300 ms of being made, where 9 of the 10 misses are protocol misses (the pose made during the countdown, or the hand not lowered out of view between cues) and 1 is late. 4 false OPEN entries in 60 s of no poses, all while hovering with flat, spread hands that pass every OPEN rule. The C.7 thresholds stay; Phase 5 tunes them with COBRA's hands. | COBRA | Final |
| DEC-26 | G2 closes with two items open, to be refined later (2026-12-16): false pinches from fists (7 in session_01's no-pinch block; PINCH_INDEX_EXT_MIN stays 0.45; replays show 0.75 removes them and keeps 20/20 cued pinches) and TD fps in session_01 (54.7 vs ≥ 55; the session_02 runs measured 59.2 and 58.6). Also deferred: vectorising `overlay_rows` (two-hand adapter frames sit near 1 ms). | COBRA | Final |

New decisions go here with an ID, and COBRA approves any change to a decision marked Final.

## 11. Review focus (failure modes the tests must pin)

These five are the most likely to bite a player. Each one has an owning test.

1. **Tracking dropout or hand-identity swap mid-gesture.** MediaPipe drops a hand for a few frames or swaps the left/right labels.
   - Expect: a grabbed endpoint holds its last good position; no phantom preview, create or delete; no stuck mute; a held whammy or growl holds while stale and resets when the hand is dropped (never a stuck dive).
   - Tests: `test_identity_swap_keeps_stable_ids` and `test_hand_dropout_holds_for_hand_lost_ms` (Phase 2); `test_hand_dropout_during_grab_keeps_endpoint`, `test_dropout_during_preview_cancels_cleanly` and `test_whammy_springs_back_on_exit_and_on_hand_lost` (Phase 3).
2. **A pose firing by accident**: a relaxed hovering hand read as an open palm, a fist read as a pinch, a plucking hand flickering into a pose.
   - Expect: no role change without a deliberate, still pose; a fist never starts a pinch or a preview; a posed hand never plucks.
   - Tests: `test_relaxed_hand_never_enters` and `test_enter_needs_dwell_and_stillness` (Phase 2); `test_fist_is_not_a_pinch` (Phase 2); `test_fist_while_other_pinches_does_not_create_preview` and `test_growl_hand_never_plucks` (Phase 3); live false-pose count in G2 and G5.
3. **Frame-time spikes** (a TD hitch makes dt 50–150 ms). Expect: a fast cross is still detected (segment crossing, not proximity), force doesn't explode, and the whammy doesn't jump (it's position-based, not velocity-based). Tests: `test_fast_cross_detected_with_large_dt`, `test_speed_clamped_on_dt_spike`, `test_whammy_is_position_based` (Phase 3).
4. **A fingertip on the crossing point of two strings** (the reel's X-shaped web). Expect: two independent machines, each string plucks once, and no cross-talk mutes. Test: `test_two_crossing_strings_independent` (Phase 3).
5. **The engine restarts or starts late.** Expect: on `/as/ready` TD re-sends every string and the current expression state (tempo, wobble, growl, bend). Plucks for strings SC doesn't know are ignored and reported with `/as/error`, and nothing crashes. Tests: `test_resync_events_recreate_all_strings` and `test_resync_includes_expression` (Phase 3), `test_unknown_string_id_reports_error` (Phase 1), live check in G5.

## 12. How Claude Code should work on this

Also in `CLAUDE.md`:
- Work one phase at a time. Read this brief and the phase PRD, write the phase's implementation plan (superpowers:writing-plans if installed; the PRD already lists tasks), then execute task by task with tests first.
- Build TD networks through the TouchDesigner MCP server. After each change: check for cook errors, save the .toe, screenshot into `docs/gates/GN/`.
- Never hard-code a tunable inside a TD network. Read it from `Config` (or `presets.scd` for sound).
- Don't change the OSC protocol without bumping `PROTOCOL_VERSION` and updating Appendix B on both sides.
- When something in a PRD turns out wrong, stop, write what you found and the proposed change in the gate report, and ask COBRA before deviating.

## 13. Appendices
- `APPENDIX_A_REEL_MEASUREMENTS.md`: what was measured in the reel and how, plus both voice auditions (A.6 acoustic, superseded; A.7 electric).
- `APPENDIX_B_OSC_PROTOCOL.md`: protocol v1, normative (rev 2 adds the expression messages).
- `APPENDIX_C_PARAMETERS.md`: every tunable with its default, unit, source and tuning range, plus the note-to-length table.
- `../refs/`: reference images (REF-Vxx from the reel, REF-Dxx diagrams, REF-Axx analysis) and the audition and reference-engine audio.
- `../../reference/`: the electric spikes (`sc_spike/`), the calibration scripts and numbers (`spike_analysis/`), the test phrases (`phrases/`) and the retired acoustic spike (`legacy_acoustic/`). These are read-only. Port them; don't import them.
