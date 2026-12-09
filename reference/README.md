# Reference material from the design phase (read-only)

Port these; don't import them. Paths inside are relative to this folder unless noted.

## `sc_spike/`
| File | What it is |
|---|---|
| `electric_reference.scd` | **The reference engine** for the electric voice: `~asCommon`, `~asPresets` (B, A, C), `~asAmp`, `~asCab`, `~asBuildVoiceDef.(name)`, `~asBuildFxDef.(name, variant)`. This is the source for Phase 1's `presets.scd` and `synthdefs.scd`. Variants: `full`, `dry` (no room), `raw` (no room, no limiter), `nolim` (room, no limiter), `debug` (full + `[w_eff, beat]` on channels 2–3). |
| `render_jobs.scd` | NRT renderer: `sclang render_jobs.scd <jobs.json>`, where jobs.json = `[{"preset", "variant", "phrase", "out", "seed", "master"?}, …]`. It has the same pluck/choke/mute/tune semantics as the live voice manager, plus the ops `bend, growl, wobble, tempo`, and seeds each pluck with `seed + 1000·id + n` (RandID = id % 64). |
| `live_check.scd` | Boots a real-time server (on the Mac, the default device; on Linux, a JACK dummy driver works), plays notes across the range plus 24 voices, and prints avgCPU and each voice's lifetime. That is how DEC-20 and the CPU numbers were measured. |
| `electric_audition.scd` | The original 3-tone audition COBRA listened to (A / B / C). Kept for history: the reference engine differs as listed in Appendix A.7. |

Headless sclang on Linux needs `QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu" XDG_RUNTIME_DIR=/tmp/runtime-root`. On macOS none of that is needed.

## `spike_analysis/`
| File | What it is |
|---|---|
| `run_jobs.py` | `run(jobs)` and `job(preset, variant, phrase, out, seed=20261209, master=None)`. They write `renders/` next to this folder. With the same seed, a render repeats bit for bit. |
| `electric_metrics.py` | Every Phase 1 metric (pitch, mute, chugs, re-tune, loudness, true peak, limiter headroom, sustain, onset, dynamics, superposition, whammy, growl response and level, wobble rates and beat lock): `python3 electric_metrics.py <renders> <phrases> <out.json>` |
| `calibration.json` | What the reference engine measured. Every Phase 1 threshold sits outside these numbers with a margin; Appendix A.7 has the table. |
| `make_phrases.py` | Generates `../phrases/*.json` exactly. |
| `handmodel.py` | The synthetic 21-landmark hand (MediaPipe order, x y z) in six poses, with the pose measurements and enter/stay rules. Its thresholds pass all six views in both 3D and 2D modes; see REF-D10. Port `hand()`, `transform()` and `pose_at()` into `tests/fixtures/handgen.py`. |

## `phrases/`
Test phrases as JSON (`{"name", "duration", "events": [{"t", "op", …}]}`), with ops `new, tune, pan, pluck, mute, free, bend, growl, wobble, tempo`:
- `audition`: the approved 22 s phrase.
- `probe`, `mute`, `retune`, `dynamics`, `strum` + `strum_solo_0…4`, `whammy`, `growl` + `growl_off`, `wobble`: the Phase 1 test phrases.
- `cpu24`, `cpu48`: the load phrases.

Copy them unchanged to `tests/fixtures/phrases/`.

## `legacy_acoustic/`
The v1 acoustic spike (`air_strings_audition.scd`: clip_reference, koto, nylon_guitar, harp) and its analysis scripts. Out of scope since DEC-12; kept so the presets can come back later. Its hard-won rules (control-rate freq, one synth per pluck, JPverb unity gain) still apply and are in CLAUDE.md.
