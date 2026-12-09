# CLAUDE.md: Air Strings working rules

You are building **Air Strings**, a hand-tracked air-string instrument: TouchDesigner for tracking, logic and visuals; SuperCollider for sound (an electric guitar that growls); OSC between them. COBRA owns the project and signs off every phase.

## Read first, every session
1. `docs/prd/00_MASTER_BRIEF.md`: the whole picture, decisions (DEC-xx), review focus.
2. The PRD of the **current phase** (`docs/prd/0N_PHASE_*.md`).
3. Appendices when you touch their area: B (OSC protocol), C (parameters), A (reel measurements and the voice auditions).
4. The latest `docs/gates/G*/GATE_REPORT.md` to see where things stand.

## How to work
- **One phase at a time.** Don't start phase N+1 until gate GN is green **and** COBRA has signed it off in the gate report.
- Each phase PRD already contains its task list. If superpowers is installed, write the plan with `superpowers:writing-plans` from the PRD, then execute it. Otherwise follow the PRD tasks directly.
- **Tests first** for every Python and SuperCollider task: write the failing test, watch it fail, implement, watch it pass, commit. One commit per task, message as in the PRD.
- **Logic lives in `td/python/airstrings/`** (pure Python: stdlib + numpy, no `td` imports except in `td_adapter.py`, no clock reads, time passed in). TouchDesigner networks stay thin and call into it.
- **Build TouchDesigner networks through the TouchDesigner MCP server.** After every change: check for cook errors, save the `.toe`, and put a screenshot in `docs/gates/GN/`.
- **No magic numbers in TD or SC code.** Tunables come from `Config` (`td/python/airstrings/config.py`) or `sc/engine/presets.scd` / `config.scd`, using the names in Appendix C.
- **OSC protocol changes** require bumping `PROTOCOL_VERSION` on both sides and updating Appendix B in the same commit.
- **The reference engine is the spec for sound.** `reference/sc_spike/electric_reference.scd` and `reference/spike_analysis/calibration.json` say what B must sound and measure like. Port them; don't import them.

## Hard rules learned the hard way (sound)
- `DWGPlucked2`'s `freq` input must be **control-rate**. An audio-rate freq corrupts everything downstream.
- One synth per pluck. `DWGPlucked2` frees its synth when `gate` drops and frees an unexcited synth at once. It **never** frees an excited voice while gate = 1, so every voice carries `DetectSilence` on the string signal.
- The voice manager must clear a string's node reference when the synth ends (it can end by itself now), so you never `n_set` a dead node.
- **Keep the amp in the voice** for B and C. One shared amp turns chords into intermodulation mush; the chord-clarity test catches it.
- **Gate after the amp.** A high-gain amp stretches the string's damping, so a mute or choke must also fade the voice's output after its amp.
- **`Limiter` delays its output by 2 × lookahead.** Keep the lookahead at 2 ms.
- The whammy is one control bus read by every voice; the wobble LFO runs on the FX synth's beat clock. Don't move either into TD timing.

## Hard rules (hands)
- A posed hand (GROWL, WHAMMY, WOBBLE, HOLD) never plucks or pinches; a pinching hand never takes a pose. A fist must never start a pinch (index guard).
- Poses are strict to enter (100 ms, still hand) and lenient to stay. Never loosen an enter rule to fix a missed pose without checking the false-pose count again.

## When the spec is wrong or unclear
Stop. Write what you found, the evidence, and the change you propose in the current gate report under **"Questions for COBRA"**, then ask. Don't silently deviate from a DEC-xx decision. New decisions get a new DEC id in the brief.

## Evidence
Every gate keeps its evidence in `docs/gates/GN/`: pytest output, doctor output, screenshots, recordings, CSV measurements and `GATE_REPORT.md` (template in `docs/gates/GATE_REPORT_TEMPLATE.md`).

## Machines
Primary: MacBook Pro M1 Pro (16 GB). Secondary: Asus TUF A15 (RTX 3050, Windows). Every gate is judged on the primary machine.
