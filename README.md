# Air Strings: PRD pack for Claude Code (rev 2)

A hand-tracked instrument in TouchDesigner with a SuperCollider voice. It recreates (and improves on) the sonicdeadhorse "draw strings in the air" reel, as **an electric guitar that growls**: amp-per-string metal tone, a growl you sweep with an open palm, a whammy bar in your fist, and a tempo-locked wobble on the horns.

## What changed in rev 2 (2026-12-09)
- **Voice:** `electric_B_per_string` is the default (DEC-03, COBRA's pick). `electric_A_one_amp` and `electric_C_brostep` ship as presets. The four acoustic presets left scope (DEC-12); their spike is in `reference/legacy_acoustic/`.
- **Expression:** open palm = growl, fist = whammy, horns = wobble (DEC-13 to DEC-15). This touches every phase:
  - Phase 2 detects the poses.
  - Phase 3 turns them into roles and OSC.
  - Phase 1 plays them.
  - Phase 4 draws them.
  - Phase 5 tunes them and adds the metalstep checklist.
- **Phase 1 was recalibrated** on a reference engine. That run found and fixed five things in the sound:
  - mutes that were too slow through the amp;
  - picking force that barely mattered;
  - a growl that dipped the level;
  - a limiter that added 20 ms of latency (a bug carried over from v1);
  - voices that never freed themselves.

  Every threshold now sits beside the number the reference measured.
- **OSC v1** gains `/as/bend`, `/as/growl`, `/as/wobble`, `/as/tempo` and `/as/fx_state`, and loses `body_wet`.
- If you already started building from rev 1: Phase 0 is unaffected except for the new `Config` fields (C.7) and the doctor's class list. Anything built for Phase 1+ follows rev 2.

## What's inside
| Path | What it is |
|---|---|
| `CLAUDE.md` | Working rules for Claude Code. Put it at the repo root. |
| `docs/prd/00_MASTER_BRIEF.md` | **Start here.** Vision, success criteria, architecture, behaviour spec (B1–B10), interaction model, module contracts, decisions log, review focus. |
| `docs/prd/01_PHASE_0_FOUNDATION.md` … `06_PHASE_5_INTEGRATION_AND_FEEL.md` | One PRD per phase, each with requirements, exact files and interfaces, test-first tasks, a gate, references and risks. |
| `docs/prd/APPENDIX_A_REEL_MEASUREMENTS.md` | What was measured in the reel, plus both voice auditions and the electric calibration table. |
| `docs/prd/APPENDIX_B_OSC_PROTOCOL.md` | The TD ↔ SuperCollider protocol, normative. |
| `docs/prd/APPENDIX_C_PARAMETERS.md` | Every tunable with its default, unit, source and tuning range: the note-to-length table, the electric preset values (C.5), and pose and expression parameters (C.7). |
| `docs/refs/video/REF-V01…V10` | Reference panels cut from the reel (create, anatomy, pluck, re-tune, vibration, sparks, web, hands, palette, strum). |
| `docs/refs/diagrams/REF-D01…D13` | Generated diagrams: architecture, interaction modes, pluck machine, OSC sequence, pitch rule, **electric sound flow**, roadmap, vibration model, geometry, **hand poses (D10)**, **expression mappings (D11)**, **hand roles (D12)**, **expression visuals mock (D13)**. |
| `docs/refs/analysis/REF-A01…A06` | Reel evidence, the acoustic audition (A02, superseded), **electric audition spectrograms (A05)** and **electric B calibration (A06)**. |
| `docs/refs/audio/` | `reference_engine_electric_B.wav` (**the Phase 1 target**, −18 LUFS) and the three electric audition WAVs as COBRA heard them (−14 LUFS). |
| `docs/gates/GATE_REPORT_TEMPLATE.md` | Template for each gate's report. |
| `reference/sc_spike/` | The electric reference engine and NRT renderer, a live CPU and voice-lifetime check, and the original audition script (read-only; Phase 1 ports it). |
| `reference/spike_analysis/` | Calibration metrics, phrase generator, job runner, `calibration.json`, and the synthetic hand model behind the pose thresholds. |
| `reference/phrases/` | The Phase 1 test phrases (JSON). Copy them to `tests/fixtures/phrases/`. |
| `reference/legacy_acoustic/` | The v1 acoustic spike, kept in case those presets come back. |

## How to use it with Claude Code
1. Create the project folder (e.g. `~/Projects/air-strings`) and copy this pack's contents into it.
2. Install the tools listed in Phase 0 §2 (TouchDesigner 2025, MediaPipe plugin, SuperCollider 3.14.1 + sc3-plugins 3.13.0, Python 3.11).
3. Open Claude Code in the folder with your TouchDesigner MCP server connected and TouchDesigner running.
4. First prompt: *"Read CLAUDE.md and docs/prd/00_MASTER_BRIEF.md, then start Phase 0 from docs/prd/01_PHASE_0_FOUNDATION.md."*
5. At the end of each phase, review `docs/gates/GN/GATE_REPORT.md`, try it yourself, then sign off (or send it back) before saying *"Start Phase N+1."*

## Calls for you to check
These were decided while writing rev 2; each is in the decisions log and is a one-line change if you disagree:
- **DEC-13 poses:** open palm (fingers spread) = growl, fist = whammy, horns = wobble. Posed hands don't pluck.
- **DEC-14 wobble:** held, not latched. Height picks 1/4 · 1/8 · 1/8T · 1/16 on a 150 BPM clock (`[` / `]` to change).
- **DEC-15 whammy:** global, move down to dive up to an octave, release to spring back.
- **DEC-17 growl makeup (+5 dB):** listen to `reference_engine_electric_B.wav` against the audition you picked. The growl and wobble sections are now as loud as the plain guitar.
