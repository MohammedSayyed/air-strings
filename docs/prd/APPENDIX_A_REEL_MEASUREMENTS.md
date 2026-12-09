# Appendix A: Reel measurements

**Source:** COBRA's iPhone screen recording of an Instagram reel by *sonicdeadhorse* ("音速死馬"). It is 55.6 s long. The reel's 16:9 picture occupies a 1206×678 px region of the recording. **All pixel values below are in that 1206-px-wide frame.** Divide by 1206 to get frame-width units.

**Method:** frames extracted at 2–20 fps and inspected; audio analysed with pYIN pitch tracking, CQT spectrograms, onset detection, RMS envelopes and stereo mid/side; string lengths read off gridded frames at moments when the pitch was stable. The evidence figure is in [REF-A01](../refs/analysis/REF-A01_video_analysis_evidence.png), with the pitch track in [REF-A03](../refs/analysis/REF-A03_reel_pitch_track_drag_section.png) and the audio overview in [REF-A04](../refs/analysis/REF-A04_reel_audio_overview.png).

## A.1 Corrections to the earlier AI-written description
| The earlier description said | Measured |
|---|---|
| Performer uses rod-like objects | Bare hands; strings are drawn between pinch points |
| Pitch probably glides continuously with length | Pitch is **quantised**: it steps through C D E♭ G A♭ |
| Reverb, delay, light chorus | Dry and mono per voice: notes drop to digital silence in under 40 ms with no tail, and a single string has side/mid of −53 dB |
| Short attack, quick decay | Sharp attack, long ring: T60 of 3.5–5 s |
| Outro jingle | None |

## A.2 Interaction timeline (selected)
| Time (s) | Event |
|---|---|
| 0.75–2.0 | Two-hand pinch; dashed preview line follows both pinch points |
| 2.1 | Right hand releases; string placed. **No sound.** |
| 3.6 | First (light) pluck: quiet, ≈ −30 dB |
| 4.10–4.70 | Left index catches the string (the ringing note is cut at 4.26), drags it into a V, and it snaps at ≈ 4.72 (onset 4.73, ≈ −5 dB) |
| 7.75–19 | Right hand pinches the right endpoint and drags it while the left hand plucks. Pitch steps up and down (see A.3) |
| 19.9–55 | More strings drawn; web of strings; strums (e.g. 50.2–51.8 s) |

## A.3 Pitch rule fit (lengths measured at stable pitches)
| t (s) | L (px) | L (frame widths) | heard | 38.97 + 12·log2(1206/L) |
|---|---|---|---|---|
| 5.00 | 322 | 0.267 | D4 (62) | 61.8 |
| 8.40 | 376 | 0.312 | C4 (60) | 59.1 |
| 9.60 | 523 | 0.434 | G3 (55) | 53.4 |
| 11.60 | 561 | 0.465 | E♭3 (51) | 52.2 |
| 13.10 | 596 | 0.494 | E♭3 (51) | 51.2 |
| 13.60 | 420 | 0.348 | A♭3 (56) | 57.2 |
| 14.05 | 279 | 0.231 | E♭4 (63) | 64.3 |
| 14.35 | 226 | 0.187 | G4 (67) | 68.0 (boundary G4/A♭4) |
| 15.20 | 84 | 0.070 | C6 (84) | 85.1 (boundary C6/D6) |
| 15.65 | 61 | 0.051 | G6 (91) | 90.6 |
| 17.65 | 542 | 0.449 | G3 (55) | 52.8 (boundary) |
| 18.10 | 571 | 0.473 | E♭3 (51) | 51.9 |

- Log fit slope is **11.81 semitones per halving of length** (physics predicts 12). RMS error is 1.12 semitones, which is within quantisation. A linear-in-length fit has 4.0 semitones RMS error, so it is rejected.
- With nearest-note snapping to {C, D, E♭, G, A♭}, the reference constant fits in the range 38.30–39.63. The centre, **38.97**, is used (≈ E♭2, 77.6 Hz, at full frame width).
- **Scale evidence:** during the drag sections every note that holds for ≥ 50 ms is one of C, D, E♭, G, A♭. Other pitch classes appear only as 0–40 ms transitions. In the multi-string section the chroma ranks E♭ > D > A♭ > C > G, with other classes at harmonic-leakage level.
- **Range heard:** about A♭2 (104 Hz) to G6/A♭6 (≈1.6 kHz).

## A.4 Sound measurements
| Quantity | Value |
|---|---|
| Re-tune while ringing | stepped; no new onset on most steps; 20–40 ms transitions |
| Mute on contact | 25–50 dB drop within 40 ms (e.g. 5.70 s: −26.5 → −71.7 dB) |
| Decay T60 | 3.5–5.0 s typical (one 1.7 s) |
| Panning | per-onset L–R difference ±2…±7 dB, following the screen x of the pluck; centred strings at 0 dB |
| Stereo | overall L/R correlation 0.97; isolated string side/mid −53 dB (mono voice, no stereo reverb) |
| Loudness / peaks | peaks reach full scale in dense strums (459 samples ≥ 0.99) |
| Velocity | the light slip-off (3.6 s) is ≈ 25 dB quieter than the full pull (4.73 s) |

## A.5 Visual measurements
- **Skeleton:** green bones, red joint dots; rings on thumb and index tips, white when idle and orange/yellow when pinching ([REF-V08](../refs/video/REF-V08_hand_overlay_style.png)).
- **String:** white core about 2–3 px; endpoint ring radius about 6 px; end-cap bars perpendicular to the string; a ruler 12–15 px to one side with about 12 evenly spaced ticks of mixed heights, all scaling with the string ([REF-V02](../refs/video/REF-V02_string_anatomy_annotated.png)).
- **Vibration:** white core plus a coloured halo, with a two-arc lens envelope widest mid-string; it decays over 1–2 s ([REF-V05](../refs/video/REF-V05_vibration_lens_glow.png)).
- **Palette:** halo hues sampled at ≈ 334° (magenta-pink), ≈ 179° (cyan) and ≈ 50–70° (yellow-green); low saturation because the halo is blended over the background ([REF-V09](../refs/video/REF-V09_glow_palette.png)). The same note showed different colours on different plucks, so colour is **not** mapped to pitch.
- **Sparks:** short white or pale-yellow streaks from the release point that spray and fall; life under 1 s ([REF-V06](../refs/video/REF-V06_sparks.png)).

## A.6 Acoustic voice audition (design-phase spike, superseded)
> Superseded by A.7. COBRA moved the voice to the electric side, and these presets left scope (DEC-12). The spike is kept in `reference/legacy_acoustic/`; the WAVs were removed from the pack.

Four presets were rendered from the same engine and the same 18 s phrase, loudness-matched to −18 LUFS (true peak ≤ −1.5 dBTP). Their spectrograms are in [REF-A02](../refs/analysis/REF-A02_voice_audition_spectrograms.png).

| Preset | String T60 at C4 (dry) | Attack centroid (C4, dry) | Character |
|---|---|---|---|
| clip_reference | 3.9 s | ≈ 2.1 kHz | plain, dry, fixed pluck point |
| koto | 2.8 s | ≈ 3.0 kHz | pick attack, zing, wooden box, small room |
| nylon_guitar | 4.8 s | ≈ 1.2 kHz | warm, guitar air/top resonances, small room |
| harp | 5.7 s | ≈ 0.9 kHz | soft, pure, long, small hall |

Measured engine behaviour in the spike: pitch accurate to within ±3 cents; mute reaches silence about 60 ms after the gate drops (≈ −40 dB by 50 ms); a 25 ms re-tune glide produces no measurable transient; and the body changes energy by only ±2 dB while shaping colour.

## A.7 Electric voice audition and calibration (rev 2)
COBRA asked for "the electric guitar side, inspired by dubstep, brostep and metalstep" and picked **"a guitar that growls"**: a metal guitar tone plus a playable wub, with the free hand sweeping the growl and a whammy dive. Three tones were rendered from the same steel string and amp on one 22 s, 150 BPM phrase:
- E♭2 chugs and a power chord;
- a lead line with a whammy dive C5 → C4 → C5;
- a 5-string strum;
- a manual growl sweep;
- a tempo-synced wobble at 1/4 → 1/8 → 1/8T;
- a ringing chord.

The audition WAVs are loudness-matched to −14 LUFS, and their spectrograms are in [REF-A05](../refs/analysis/REF-A05_electric_audition_spectrograms.png).

| Preset | What it is | What the audition showed |
|---|---|---|
| electric_A_one_amp | every string into one shared amp | the most "one guitar" grind on single notes, but the strum smears (+2 dB of pure intermodulation vs its notes) |
| **electric_B_per_string** | an amp per string | clean strums and chords (a strum equals its notes to −139 dB). **COBRA's pick (DEC-03).** |
| electric_C_brostep | amp per string + sub + comb + stronger formant | the most synth-like growl; +6 dB sub on low notes |

**Calibration of B on the reference engine** (`reference/sc_spike/electric_reference.scd`; numbers in `reference/spike_analysis/calibration.json`; plotted in [REF-A06](../refs/analysis/REF-A06_electric_B_calibration.png)):

| Quantity | Measured | Phase 1 threshold |
|---|---|---|
| Pitch (6 probe notes, E♭2 … A♭6) | +0.3 c | ≤ 5 c |
| Mute drop at 60 ms (dry; E♭2 / C4 / A♭5) | 70 / 98 / 89 dB (41 / 63 / 57 dB at 40 ms) | ≥ 40 dB |
| Chug gaps (dry / full) | ≥ 110 dB (silence) / 35 dB (room tail) | ≥ 40 dB (dry) |
| Re-tune transient / landing | ≤ +0.6 dB / ≤ 2.3 c | ≤ 3 dB / ≤ 10 c |
| Loudness / true peak (audition phrase) | −17.99 LUFS / −3.3 dBTP (unseeded −18.3 … −18.7) | −18 ± 1.5 / ≤ −1 |
| Limiter gain reduction (p95) | 0.01 dB (idle) | ≤ 0.5 dB |
| Sustain: drop 2 s after the pluck (E♭2 / C3 / C4 / C5) | 6.2 / 5.5 / 3.7 / 8.3 dB | ≤ 10 dB |
| Note loudness spread E♭2 … A♭6 | 6.2 LU | ≤ 8 LU |
| Onset (scheduled pluck → −20 dB of peak) | 3.3–8.5 ms (incl. the 4 ms limiter) | ≤ 10 ms |
| Dynamics (force 0.1 → 0.95): peak / level 1 s later | 12.9 dB / 23.6 dB | ≥ 9 / ≥ 15 dB |
| Strum minus the sum of its notes (B / C / A) | −139 / −139 / +2 dB | ≤ −60 (B, C) |
| Whammy: holds / ramp tracking / new pluck while bent | +1 c / ≤ 26 c / +0.3 c | ≤ 10 / ≤ 60 / ≤ 10 c |
| Growl: response centre vs w (Spearman / w 1 ÷ w 0) | 0.99 / ×1.84 | ≥ 0.9 / ≥ ×1.5 |
| Growl level vs bypass: mean / per step | −0.1 LU / −3.1 … +2.6 LU | ±2 / ±4 LU |
| Wobble rates (1/4, 1/8, 1/8T, 1/16 at 150; 1/16 at 120) | 2.500 / 5.000 / 7.500 / 10.000 / 8.004 Hz | ±1 % |
| Wobble rate change | lands exactly on the next beat; max step 0.04; w at beats ≤ 0.002 | on the beat ± 2 ms; ≤ 0.08; ≤ 0.02 |
| CPU, live (2.3 GHz Xeon core, 256 buffer) | FX alone 5 %; 24 voices 12.7 %; 48 voices 18 % (C 23 %) | < 35 % / < 50 % on the M1 Pro |
| Voice lifetime after the last pluck | 3.8 s (A♭6) … 12 s (E♭2); all gone in about 14 s | 0 voices within 20 s |

**Changes from the audition that COBRA heard** (each measured; reference render in `docs/refs/audio/reference_engine_electric_B.wav`):
- Mutes are gated after the amp. Before, a low note was only 8 dB down 60 ms after the mute (DEC-18).
- Pluck force drives the amp. Before, force 0.1 and 0.95 differed by 0.7 dB (DEC-16).
- The growl gets +5 dB makeup. Before, it ran about 5 LU under the plain guitar, and the wobble section sat 10 LU under the riff (DEC-17).
- The limiter lookahead drops from 10 to 2 ms, cutting its delay from 20 to 4 ms (DEC-19).
- Voices free themselves; before, they never ended (DEC-20).
- The whammy moves to a shared bend bus and the wobble locks to a beat clock (DEC-14, DEC-15). Same sound, but now global and on the grid.

