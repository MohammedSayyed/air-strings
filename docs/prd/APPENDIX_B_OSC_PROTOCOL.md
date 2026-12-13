# Appendix B: OSC protocol v2 (normative, pack rev 2)

Both sides must implement exactly this. Any change bumps `PROTOCOL_VERSION` in `td/python/airstrings/osc_protocol.py` **and** `~asProtocolVersion` in `sc/engine/config.scd`, plus this file.

> Rev 2 of the pack redefines v1 before anything shipped: the preset names are electric, `body_wet` is gone, and the expression messages (`/as/bend`, `/as/growl`, `/as/wobble`, `/as/tempo`, `/as/fx_state`) are new. Code written against the v1 pack's acoustic draft must follow this file.
>
> **v2** (2026-12-09, DEC-23) adds time-stamped sending (**Timing** below). Messages and arguments are unchanged.

- **Transport:** UDP on localhost. TD → SC goes to **127.0.0.1:57120** (sclang). SC → TD goes to **127.0.0.1:7401** (TD OSC In DAT for events, OSC In CHOP for `/as/fx_state`).
- **Timing (v2):** TD sends every message inside an OSC bundle. The bundle's time tag is its send time + `OSC_LATENCY_MS` (30 ms, Appendix C). Time tags are NTP time from the system clock, which both sides share. SC plays the bundle's server commands at that time tag, to the sample, so command-path delays shorter than the latency never reach the audio.
  - A bundle that arrives after its time tag plays at once (late).
  - A plain message also plays at once.
  - Stamp everything or nothing: a plain mute could overtake its stamped pluck.
  - Replies (`/as/pong`, `/as/stats`, `/as/error`, …) are answered on arrival.
- **Types:** `i` = int32, `f` = float32, `s` = string. Arguments are positional.
- **IDs:** TD assigns string ids, which are positive int32s, increase monotonically during a session and are never reused.
- **Ranges:** SC clamps every float to the range given here and drops NaN or Inf with an `/as/error`.
- **Idempotency:** `new` for an existing id updates it; `free`, `mute` and `tune` for an unknown id produce `/as/error` and are otherwise ignored. Expression messages are absolute states, so repeating one is harmless.

## B.1 TD → SC

| Address | Args | Meaning |
|---|---|---|
| `/as/hello` | `i proto` | TD announces itself. SC replies `/as/ready`. Sent at TD start and every 2 s until `/as/ready` arrives. |
| `/as/preset` | `s name` | Switch preset: `electric_B_per_string` (default), `electric_A_one_amp`, `electric_C_brostep`. Mutes every ringing voice (35 ms) and swaps the FX synth (50 ms fade out and in). The expression state (bend, growl, wobble, tempo) carries over. The beat clock restarts. |
| `/as/string/new` | `i id, f midi, f pan, f length` | Register a string: midi 39–92, pan −1…1, length in frame widths (informational). **Makes no sound.** |
| `/as/string/tune` | `i id, f midi` | Set the string's note. If a voice is ringing, it glides there over `RETUNE_GLIDE` (25 ms) **without re-attack**. Future plucks use the new note. |
| `/as/string/pan` | `i id, f pan` | Update pan for the ringing voice and future plucks. |
| `/as/string/pluck` | `i id, f pos, f force` | Pluck: choke the string's ringing voice (`CHOKE_RELEASE` 8 ms), then start a new voice with pos 0–1 (along the string from A) and force 0–1. Force sets the excitation and the drive of that string's amp. |
| `/as/string/mute` | `i id, f release` | Damp the ringing voice (gate 0, after the amp) over `release` seconds (0.005–0.5; default `MUTE_RELEASE` 0.035). Does nothing if silent. |
| `/as/string/free` | `i id` | Mute (8 ms) and forget the string. |
| `/as/all/mute` | — | Mute every ringing voice (35 ms). |
| `/as/all/free` | — | Free every string. |
| `/as/bend` | `f st` | **Whammy.** Bend every ringing voice and every new pluck by `st` semitones (−12 … +2) through the bend bus (lag 40 ms). 0 = no bend. |
| `/as/growl` | `f depth, f w` | **Growl.** depth 0–1 (growl mix, lag 50 ms); w 0–1 (vowel u · o · a · e · i, lag 30 ms). While the wobble is on, the LFO drives the vowel and `w` is remembered for when it stops. |
| `/as/wobble` | `i on, i div` | **Wobble.** on 0/1 (30 ms crossfade); div 1–4 = 1/4, 1/8, 1/8T, 1/16. A changed div takes effect on the next beat. |
| `/as/tempo` | `f bpm` | Beat-clock tempo, 60–200. Takes effect at once; the beat phase stays continuous. |
| `/as/param` | `s key, f value` | Live tweak. Keys: `master` (0–2), `room_mix` (0–0.4), `pan_width` (0–1), `level_reply` (0 or 1), `fx_reply` (0 or 1). Unknown key → `/as/error`. |
| `/as/ping` | `i seq` | Latency probe. SC replies `/as/pong i seq` immediately. |
| `/as/stats?` | — | SC replies `/as/stats`. |

## B.2 SC → TD

| Address | Args | Meaning |
|---|---|---|
| `/as/ready` | `i proto, s preset, i samplerate` | Engine up, or restarted. **TD must answer with its full resync:** `/as/string/new` for every live string, then `/as/preset` if TD's preset differs, then `/as/tempo`, `/as/wobble`, `/as/growl` and `/as/bend` with TD's current expression state. |
| `/as/pong` | `i seq` | Reply to `/as/ping`. |
| `/as/error` | `s message` | Any rejected message, such as an unknown id, bad args, NaN or an unknown preset or key. |
| `/as/stats` | `f avgCPU, f peakCPU, i voices, i strings` | Reply to `/as/stats?`. |
| `/as/fx_state` | `f w_eff, f depth, f bend, f beat` | About 60 Hz while `fx_reply` = 1 (the default). `w_eff` is the vowel the growl is using (the LFO while wobbling), `depth` the lagged growl mix, `bend` the bend bus in semitones, and `beat` the fraction of the current beat (0 → 1; a drop marks a new beat). Drives the wub glow and the beat pulse (Phase 4). |
| `/as/level` | `f rmsL, f rmsR` | Optional. About 30 Hz for visual reactivity; off by default (`/as/param level_reply 1` enables it). |

## B.3 Event → message mapping (TD side, `events_to_osc`)

| Core event | Messages |
|---|---|
| `StringCreated(id, a, b, note, pan)` | `/as/string/new id note pan length` |
| `StringRetuned(id, note)` | `/as/string/tune id note` |
| `StringMoved(id, a, b, pan)` | `/as/string/pan id pan`, only if \|Δpan\| > 0.02 since the last sent pan for this id |
| `StringPlucked(id, pos, force, pan, …)` | `/as/string/pan id pan` if the pan changed, then `/as/string/pluck id pos force` |
| `StringMuted(id, release)` | `/as/string/mute id release` |
| `StringDeleted(id)` | `/as/string/free id` |
| `AllCleared` | `/as/all/free` |
| `BendChanged(st)` | `/as/bend st` |
| `GrowlChanged(depth, w)` | `/as/growl depth w` |
| `WobbleChanged(on, div)` | `/as/wobble on div` |
| `TempoChanged(bpm)` | `/as/tempo bpm` |
| `PreviewChanged`, `PreviewCleared`, `CreateRefused`, `RoleChanged` | none (visual only) |

The core emits expression events only when a value changes by at least `EXPR_SEND_EPS_W` (0.01, depth and w) or `EXPR_SEND_EPS_ST` (0.02 st, bend), at most one of each per frame. A spring-back to exactly 0 is always sent. Wobble and tempo are sent on any change.

Ordering: messages from one frame go in event order, in one bundle stamped with the frame's send time + `OSC_LATENCY_MS` (**Timing** above). If TD's OSC Out DAT cannot set a time tag, `osc_protocol.py` builds the bundle bytes and TD sends them over UDP (Phase 3). The engine tolerates a pan arriving just after its pluck.

## B.4 Example (one string's life, then the expression)
See [REF-D04](../refs/diagrams/REF-D04_osc_sequence.png).

```
TD → /as/hello 2
SC → /as/ready 2 "electric_B_per_string" 48000
TD → /as/string/new 7 62.0 0.10 0.27
TD → /as/string/mute 7 0.035          (finger caught it; silent so no-op)
TD → /as/string/pluck 7 0.31 0.72     (snap)
TD → /as/string/tune 7 63.0           (endpoint dragged one step)
TD → /as/bend -7.5                    (fist pushed down: string 7 dives)
TD → /as/bend 0.0                     (hand opened: springs back)
TD → /as/growl 1.0 0.62               (open palm, fairly high)
TD → /as/wobble 1 2                   (horns, middle-low: 1/8)
SC → /as/fx_state 0.41 1.0 0.0 0.73   (60 Hz while it plays)
TD → /as/wobble 0 2                   (horns released)
TD → /as/growl 0.0 0.62               (no growl pose held)
TD → /as/string/mute 7 0.035          (finger rests on it)
TD → /as/string/free 7                (deleted)
```
