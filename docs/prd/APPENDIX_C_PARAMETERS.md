# Appendix C: Parameters (defaults, units, sources)

These names are normative. In `td/python/airstrings/config.py` each one is a field of `Config` with the same name in lower case; for example `CATCH_RADIUS` becomes `config.catch_radius`. Sound parameters live in `sc/engine/presets.scd` and `config.scd`.

**Units:** W = frame widths (§4.1 of the brief); s = seconds; st = semitones.

**Source column:**
- *reel* = measured from the reel (Appendix A).
- *spike* = verified in a design-phase spike: the acoustic audition (v1) or the electric reference (rev 2, `reference/spike_analysis/calibration.json`).
- *model* = checked on the synthetic hand model (`reference/spike_analysis/handmodel.py`, [REF-D10](../refs/diagrams/REF-D10_hand_postures.png)).
- *design* = Claude's starting value.

Tune *design* and *model* values in Phase 5.

## C.1 Coordinates and tracking
| Name | Default | Unit | Source | Tune range | Notes |
|---|---|---|---|---|---|
| FRAME_ASPECT | 0.5625 | H/W | design | — | 1280×720 |
| ONE_EURO_MIN_CUTOFF | 1.5 | Hz | design | 0.8–3 | all 21 landmarks, x, y and z |
| ONE_EURO_BETA | 6.0 | per W/s | design (simulated) | 2–15 | higher = less lag on fast moves; 6 gives about 28 % residual jitter and 0.013 W lag at 1 W/s |
| ONE_EURO_D_CUTOFF | 1.0 | Hz | design | — | |
| HAND_LOST_MS | 150 | ms | design | 80–300 | hold the last good hand state this long |
| HAND_MATCH_MAX_DIST | 0.15 | W | design | 0.08–0.25 | max wrist jump for identity matching |
| MAX_HANDS | 2 | — | design | — | extra hands are ignored |
| CAMERA_ON_AT_START | false | bool | COBRA | — | the webcam and tracking stay off when the project opens until the Camera switch (`/project1/input`, key C) turns them on |

## C.2 Pinch and modes
| Name | Default | Unit | Source | Tune range | Notes |
|---|---|---|---|---|---|
| PINCH_ON_RATIO | 0.25 | — | design | 0.15–0.35 | thumb–index tip distance ÷ wrist–middle-MCP distance |
| PINCH_OFF_RATIO | 0.40 | — | design | 0.30–0.55 | must be > PINCH_ON_RATIO |
| PINCH_MIN_FRAMES | 2 | frames | design | 1–4 | debounce for both edges |
| PINCH_INDEX_EXT_MIN | 0.45 | — | model | 0.40–0.60 | a pinch can only start while the index extension (C.7) is ≥ this; a fist reads 0.33–0.41, a pinch 0.49–0.82 |
| GRAB_RADIUS | 0.035 | W | design | 0.02–0.06 | pinch onset this close to an endpoint grabs it |
| L_MIN | 0.04 | W | design | 0.03–0.06 | shortest string; a release below this deletes |
| MAX_STRINGS | 24 | — | design | 12–32 | creation beyond this is refused |
| PAN_WIDTH | 0.7 | — | reel | 0.4–1.0 | pan = clamp((x − 0.5)·2·PAN_WIDTH) |
| PAN_SEND_EPS | 0.02 | — | design | — | minimum pan change worth sending |

## C.3 Pitch
| Name | Default | Unit | Source | Notes |
|---|---|---|---|---|
| PITCH_REF_MIDI_AT_FULL_WIDTH | 38.97 | midi | reel | midi = ref + 12·log2(1/L); a full-width string is E♭2 (DEC-21) |
| SCALE_ROOT | 0 | pitch class | reel | 0 = C |
| SCALE_STEPS | (0, 2, 3, 7, 8) | st | reel | C D E♭ G A♭ ("Hirajōshi") |
| MIDI_MIN / MIDI_MAX | 39 / 92 | midi | reel | E♭2 … A♭6 |
| NOTE_HYSTERESIS_ST | 0.2 | st | design | a step only changes once the continuous pitch is this far past the midpoint between notes |

**Note ↔ length table** (default ref, nearest-note snapping, no hysteresis; px at 1280 wide):

| Note | MIDI | Hz | L range (W) | px at 1280 |
|---|---|---|---|---|
| E♭2 | 39 | 77.8 | 0.889 – ∞ | 1138–∞ |
| G2 | 43 | 98.0 | 0.770 – 0.889 | 985–1138 |
| A♭2 | 44 | 103.8 | 0.666 – 0.770 | 853–985 |
| C3 | 48 | 130.8 | 0.560 – 0.666 | 717–853 |
| D3 | 50 | 146.8 | 0.514 – 0.560 | 658–717 |
| E♭3 | 51 | 155.6 | 0.445 – 0.514 | 569–658 |
| G3 | 55 | 196.0 | 0.385 – 0.445 | 493–569 |
| A♭3 | 56 | 207.7 | 0.333 – 0.385 | 426–493 |
| C4 | 60 | 261.6 | 0.280 – 0.333 | 359–426 |
| D4 | 62 | 293.7 | 0.257 – 0.280 | 329–359 |
| E♭4 | 63 | 311.1 | 0.222 – 0.257 | 285–329 |
| G4 | 67 | 392.0 | 0.192 – 0.222 | 246–285 |
| A♭4 | 68 | 415.3 | 0.167 – 0.192 | 213–246 |
| C5 | 72 | 523.3 | 0.140 – 0.167 | 179–213 |
| D5 | 74 | 587.3 | 0.128 – 0.140 | 164–179 |
| E♭5 | 75 | 622.3 | 0.111 – 0.128 | 142–164 |
| G5 | 79 | 784.0 | 0.096 – 0.111 | 123–142 |
| A♭5 | 80 | 830.6 | 0.083 – 0.096 | 107–123 |
| C6 | 84 | 1046.5 | 0.070 – 0.083 | 90–107 |
| D6 | 86 | 1174.7 | 0.064 – 0.070 | 82–90 |
| E♭6 | 87 | 1244.5 | 0.056 – 0.064 | 71–82 |
| G6 | 91 | 1568.0 | 0.048 – 0.056 | 62–71 |
| A♭6 | 92 | 1661.2 | 0.040 – 0.048 | 51–62 |

## C.4 Plucking
| Name | Default | Unit | Source | Tune range | Notes |
|---|---|---|---|---|---|
| CATCH_RADIUS | 0.010 | W | design | 0.006–0.016 | about 13 px at 1280 |
| S_MARGIN | 0.03 | — | design | 0.02–0.08 | no catching right at the ends |
| RELEASE_DISPLACEMENT | 0.030 | W | reel | 0.018–0.045 | full pull in the reel ≈ 30–40 px at 1206 |
| MIN_PLUCK_DISPLACEMENT | 0.006 | W | design | 0.003–0.012 | below this, backing off is a rest-mute, not a pluck |
| FAST_CROSS_MIN_SPEED | 0.6 | W/s | design | 0.3–1.2 | perpendicular speed for a cross without a catch |
| FORCE_SPEED_REF | 2.0 | W/s | design | 1.0–3.5 | speed that gives the full speed term |
| DT_MIN | 0.0083 | s | design | — | speed uses max(dt, DT_MIN), so a duplicate timestamp can't explode force; the speed term saturates at 1 |
| PLUCK_WHILE_GRABBED | true | bool | reel | — | a string held by one hand can be plucked by the other |
| MUTE_RELEASE (core) | 0.035 | s | reel | — | sent with StringMuted |
| PLUCK_DEBOUNCE_MS | 60 | ms | design | 30–120 | per (string, finger); also the cooldown after leaving a pose |
| PLUCKER_LANDMARK | 8 | index | reel | — | index fingertip of a FREE hand |

## C.5 Sound (`sc/engine/presets.scd`; values from the electric reference, rev 2)

**Per preset** (`~asPresets`):

| Name | electric_B_per_string (default) | electric_A_one_amp | electric_C_brostep | Notes |
|---|---|---|---|---|
| perString | true | false | true | amp in the voice (true) or on the bus (false) |
| drive | 30 | 18 | 45 | first-stage gain at force ≥ 0.85 |
| sub | 0 | 0 | 0.6 | sine at f under notes below 220 Hz, following the string's level |
| comb | 0 | 0 | 0.35 | metallic comb on the growl, 90 + 260·w Hz, decay 0.06 s |
| formantGain | 3.0 | 3.0 | 4.5 | formant vs wah balance in the growl |
| roomMix | 0.10 | 0.10 | 0.08 | JPverb mix |
| master | 0.39 | 0.22 | 0.34 | → −18 LUFS on `audition.json` (measured −17.99 / −17.91 / −17.87) |

**Shared** (`~asCommon`):

| Block | Values | Notes |
|---|---|---|
| excitation | envelope 0.2 / 0.5 / 0.8 ms (curves 2, −2, −4); 85 % noise + 15 % push; noise LPF 10 kHz × (0.4 + 0.9·force), clipped to 800–18 000 Hz; level × force.linlin(0, 1, 0.15, 1) | a pick, not a finger |
| string | `DWGPlucked2`; T60 = 5.5 s at C4 × (261.63/f)^0.4 → c1 = 6.91 / T60; c3 8; mistune 1.0003; mp 0.6; gc 0.003; pos = 0.6·pos + 0.4·0.12 (clipped 0.03–0.97); tension mod 0.004 × force over 0.08 s | steel, long sustain |
| pickup | RLPF 3200 Hz, rq 0.6; BHiPass4 60 Hz | |
| amp | BHiPass4 110 (rq 0.7) → BPeakEQ 800 Hz (rq 1.0, +6 dB) → LPF 6500 → `tanh(x·driveEff + 0.12) − tanh(0.12)` → LeakDC → BPeakEQ 1500 (rq 1.0, +3 dB) → `tanh(x·3.5)` → LeakDC × 0.45 | per string for B and C |
| dynamics | driveEff = drive × min(1, ((0.15 + 0.85·force) / (0.15 + 0.85·0.85))^2.5) | DEC-16: force 0.1 → 13 dB quieter, cleaner |
| gate | `Env([1, 1, 0], [0, 1], -4, releaseNode: 1)`, timeScale = release, after the amp | DEC-18 |
| voice out | Pan2(pick × 0.5, pan) | |
| silence | `DetectSilence` on the string: 1e-5 (−100 dBFS) for 0.25 s, doneAction 2 | DEC-20 |
| cab | BHiPass4 75 (rq 0.7); BPeakEQ 110 Hz (rq 0.9, +4 dB), 420 Hz (rq 1.2, −5 dB), 2600 Hz (rq 1.0, +3 dB); BLowPass4 5200 and 7500 (rq 0.7) | |
| growl formants | F1 [300, 500, 730, 530, 270], F2 [870, 1000, 1090, 1840, 2290], F3 [2240, 2400, 2440, 2480, 3010] Hz for u · o · a · e · i (IEnvGen over w·4); BBandPass rq 0.25 / 0.2 / 0.18, gains 1.0 / 0.8 / 0.5 | |
| growl wah | BBandPass at 350 × 2^(2.6·w) Hz (clipped 200–4000), rq 0.45, gain 2.0 | |
| growl mix | growl = (formants × formantGain + wah × 2.0) × 0.6; out = x·(1 − d) + tanh(growl) × **1.78** × d; d = Lag(depth, 0.05); w Lag 0.03 | makeup = +5 dB (DEC-17) |
| wobble | beat = Phasor.kr(0, bpm/60·ControlDur, 0, 1); div latched on each wrap; LFO = (1 − \|2·frac(beat·div) − 1\|)^1.5 × lfoDepth (1); w_eff = w·(1 − on) + LFO·on with on = Lag(lfoOn, 0.03) | DEC-14 |
| room | JPverb t60 0.5, damp 0.5, size 0.7, earlyDiff 0.707, modDepth 0.1, modFreq 2.0, low 1.0, mid 1.0, high 0.5, lowcut 500, highcut 2000 | |
| limiter | Limiter 0.84 (−1.5 dBFS sample ceiling), lookahead 0.002 s (4 ms delay) | DEC-19 |

**Engine-wide** (`sc/engine/config.scd`):

| Name | Default | Notes |
|---|---|---|
| MUTE_RELEASE | 0.035 s | the reel chokes in about 40 ms; measured ≥ 41 dB down by 40 ms (dry) |
| CHOKE_RELEASE | 0.008 s | old voice when re-plucked |
| RETUNE_GLIDE | 0.025 s | Lag.kr on control-rate freq |
| BEND_LAG | 0.04 s | Lag.kr on the bend bus inside each voice |
| BEND range | −12 … +2 st | clamped by the OSC API |
| TEMPO_BPM | 150 | clamped 60–200 by the OSC API |
| FX_REPLY_HZ | 60 | `/as/fx_state` rate |
| VOICE_CAP | 48 | steal the oldest voice with an 8 ms choke |
| SERVER | 48 kHz, hardware buffer 256, block 64, memSize 65536 KB, numRGens 64, 2 outputs | |
| Test seeding | voice seed = base + 1000·id + n, rid = id % 64; humanise seeded the same way | base 20261209 in tests |
| Humanise (live) | force × (1 ± 0.06), pos ± 0.02 | no pitch jitter |

## C.6 Visuals (at 1280×720; scale with width)
| Name | Default | Source | Notes |
|---|---|---|---|
| BG_BRIGHTNESS / BG_SATURATION | −15 % / −20 % | design | so the glow reads |
| BONE_COLOR / JOINT_COLOR | #2DB83D / #B5121B | reel | REF-V08 |
| RING_IDLE / RING_PINCH | #FFFFFF / #FF9A3C | reel | thumb and index tip rings |
| BONE_WIDTH / JOINT_RADIUS | 3 px / 4 px | reel | REF-V08, P4-R02 (added in Phase 2, COBRA 2026-12-13) |
| RING_RADIUS / STROKE | 9 px / 2 px | reel | tip rings (added in Phase 2, COBRA 2026-12-13) |
| CORE_WIDTH | 2.5 px | reel | white core |
| ENDPOINT_RING_RADIUS | 6 px | reel | |
| END_CAP | from −0.012 W (non-ruler side) to the ruler line | reel | perpendicular bar |
| RULER_OFFSET / DIVISIONS | 0.012 W / 12 | reel | ruler on the side of +n |
| TICK_LONG / TICK_SHORT | 0.007 W / 0.0035 W | reel | alternate |
| PREVIEW_DASH / GAP | 10 px / 8 px | reel | REF-V01 |
| PALETTE | #FF4FD8, #4FF6FF, #D8FF4F | reel hues | cycles per pluck (DEC-07); resting strings keep 10 % of the last tint |
| VIS_FREQ_HZ | 8 + 6·(1 − clamp(L/0.6, 0, 1)) | design | 8–14 Hz, shorter = faster |
| VIS_DECAY_TAU | 0.45 + 0.45·clamp(L/0.6, 0, 1) s | design | glow τ = 1.3 × this |
| VIS_MODES | 6 | design | REF-D08 |
| SPARK_COUNT | 20 + 40·force | design | |
| SPARK_SPEED | 0.25–0.8 W/s | design | 140° cone around the snap-back direction, plus an upward bias |
| SPARK_GRAVITY / DRAG | 1.4 W/s² / 1.2 s⁻¹ | design | |
| SPARK_LIFE | 0.35–0.9 s | reel | |
| SPARK_COLOR | white → #FFF6C8 | reel | streak length ≈ speed × 0.03 s |
| WHAMMY_SAG_PER_ST | 0.004 | design | sag(s) = this × \|bend\| × L × sin(πs), down the screen for a dive, up for a pull-up ([REF-D13](../refs/diagrams/REF-D13_expression_visuals_mock.png)) |
| GROWL_HALO_WIDTH_GAIN | 0.8 | design | halo width × (1 + this × depth) |
| GROWL_GLOW_GAIN | 1.0 | design | halo intensity × (1 + this × depth × w_eff) |
| FX_STATE_STALE_S | 0.25 | design | older `/as/fx_state` → fall back to the core's growl values |
| ROLE_RING_RADIUS / WIDTH | 0.035 W / 4 px | design | palm ring for posed hands |
| ROLE_COLORS | GROWL #4FF6FF · WHAMMY #FF3B3B · WOBBLE #FF4FD8 · HOLD #8A8A8A | design | pinch rings stay #FF9A3C |
| BEAT_PULSE_SCALE / DECAY | 1.3 / 0.15 s | design | WOBBLE ring kick on each beat wrap |
| FPS_TARGET | 60 | design | |

## C.7 Poses and expression (rev 2)
| Name | Default | Unit | Source | Tune range | Notes |
|---|---|---|---|---|---|
| POSTURE_METRIC | "auto" | — | design | auto / 3d / 2d | 3d when the tracker gives z, else the 2D fallback |
| NOMINAL_REACH | index 1.86, middle 1.95, ring 1.87, pinky 1.64 | hand sizes | model | ±10 % | 2D fallback: extension = (\|tip − wrist\| ÷ hand size) ÷ this, capped at 1 |
| OPEN_EXT_MIN | 0.92 | — | model | 0.88–0.96 | all four fingers ≥ this to **enter** OPEN (a relaxed hand reads 0.61–0.91) |
| EXT_MIN | 0.85 | — | model | 0.75–0.92 | index and pinky ≥ this to enter HORNS |
| CURL_MAX | 0.60 | — | model | 0.50–0.70 | "curled": all four for FIST, middle and ring for HORNS (fists read 0.30–0.50) |
| THUMB_OUT_MIN | 0.40 | — | model | 0.30–0.55 | \|lm4 − lm5\| ÷ hand size, to enter OPEN |
| PALM_AREA_MIN | 0.15 | — | model | 0.08–0.25 | area(lm0, lm5, lm17) ÷ hand size², to enter OPEN (side-on palms fail) |
| SPREAD_MIN_DEG | 25 | ° | model | 15–35 | angle between index and pinky, to enter OPEN (open 33–50°, relaxed 22°) |
| OPEN_STAY_PALM_AREA | 0.10 | — | model | — | OPEN stays while no finger is curled and palm area ≥ this |
| FIST_STAY_EXT_MAX | 0.75 | — | model | — | FIST stays while at most one finger reaches this |
| HORNS_STAY_EXT_MIN / CURL_MAX | 0.70 / 0.75 | — | model | — | HORNS stays while index and pinky ≥ 0.70 and middle and ring ≤ 0.75 |
| POSTURE_ENTER_S | 0.10 | s | design | 0.06–0.20 | the raw pose must hold this long… |
| POSTURE_STILL_SPEED | 1.0 | W/s | design | 0.5–2.0 | …with the wrist at or below this speed the whole time (plucking moves are faster) |
| POSTURE_EXIT_S | 0.10 | s | design | 0.06–0.20 | out of the pose this long to leave |
| GROWL_Y_HIGH / GROWL_Y_LOW | 0.10 / 0.46 | W | design | — | palm y → w (high hand = "i", bright) |
| WHAMMY_ST_PER_W | 48 | st/W | design | 30–80 | a fist moved 0.258 W down reaches −12 st |
| WHAMMY_DEADZONE_W | 0.008 | W | design | 0.004–0.02 | around the closing point |
| WHAMMY_MIN_ST / WHAMMY_MAX_ST | −12 / +2 | st | design | — | |
| WOBBLE_Y_HIGH / WOBBLE_Y_LOW | 0.10 / 0.46 | W | design | — | four equal zones, top = div 4 (1/16), bottom = div 1 (1/4) |
| WOBBLE_ZONE_HYST_W | 0.015 | W | design | 0.005–0.03 | |
| TEMPO_BPM / TEMPO_STEP | 150 / 5 | BPM | design | 60–200 | `[` and `]` |
| TEMPO_MIN / TEMPO_MAX | 60 / 200 | BPM | design | — | |
| EXPR_SEND_EPS_W | 0.01 | — | design | — | minimum depth or w change worth sending |
| EXPR_SEND_EPS_ST | 0.02 | st | design | — | minimum bend change worth sending (0 always sent) |
| OSC_LATENCY_MS | 30 | ms | COBRA | 20–60 | every TD → SC message goes in a bundle stamped send time + this; the engine plays it at the stamp (DEC-23). Longer absorbs more command-path delay and adds that much to every gesture |
