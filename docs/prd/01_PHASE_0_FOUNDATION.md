# Phase 0: Foundation (PRD + implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A repo and toolchain where TouchDesigner, the MediaPipe plugin, SuperCollider (with sc3-plugins), the Python test suite and OSC all work and are proven by one `doctor` command.
**Architecture:** see brief §4. This phase builds only the skeleton: empty components, the Python path, the OSC round trip and tracking visible on screen.
**Tech stack:** TouchDesigner 2025 Official, MediaPipe TD plugin, SuperCollider 3.14.1 (DEC-24; was 3.13.0) + sc3-plugins 3.13.0, Python 3.11 venv (pytest, numpy, python-osc, soundfile, scipy, librosa, pyloudnorm).
**Spec:** `docs/prd/00_MASTER_BRIEF.md` (read first), Appendix B (ports), Appendix C (Config fields).

## Global constraints
- Versions exactly as in brief §3. If SC 3.14.x is installed, the doctor decides whether it is acceptable (DWGPlucked2 and JPverb must load and render).
- The `airstrings` package imports only stdlib and numpy; only `td_adapter.py` may touch TD.
- Ports: TD → SC is 57120; SC → TD is 7401.
- Every task ends in a commit. Evidence goes in `docs/gates/G0/`.

## Review focus (this phase)
1. sclang missing from PATH or in a non-default install folder → the doctor must say exactly where it looked and how to set `SCLANG`.
2. macOS Gatekeeper silently blocking sc3-plugins → the doctor must detect "class exists but UGen not installed" (the render is silent or the server logs "not installed") and print the `xattr` fix.
3. The webcam is busy in another app → MediaPipe shows no frames; the G0 checklist must catch it (landmark update rate is 0).

---

## 1. Requirements
| ID | Requirement |
|---|---|
| P0-R01 | Repo layout per brief §4.2; `git init`; `.gitignore` covers `.venv/`, `__pycache__/`, `td/Backup/`, `*.wav` outside `docs/refs/audio`, `out/`. |
| P0-R02 | `CLAUDE.md` from this pack sits at the repo root. |
| P0-R03 | `td/python/airstrings/config.py` defines a frozen `Config` with **every** Appendix C name (lower-case) from C.1–C.4, C.6 and C.7 and its default; `DEFAULT = Config()`. Sound values (C.5) live in SuperCollider, not here. |
| P0-R04 | `tools/doctor.py` checks and prints PASS/FAIL for: Python packages; `sclang` found; SC version; the sc3-plugins classes `DWGPlucked2` and `JPverb` and the core classes the electric voice uses (`BHiPass4`, `BLowPass4`, `BPeakEQ`, `BBandPass`, `DetectSilence`, `RandID`); a 1 s NRT render with `DWGPlucked2` that is not silent; OSC round trip average < 5 ms. It exits non-zero on any FAIL. |
| P0-R05 | `td/AirStrings.toe` has components `input` (MediaPipe hands), `core` (Python path + import), `io` (`osc_out`, `osc_in`), `debug` (ping button, Perform CHOP) and `out_window`. There are no cook errors. |
| P0-R06 | MediaPipe is configured for hand tracking only, 2 hands, camera flip ON, 1280×720 (60 fps if the camera supports it). |
| P0-R07 | TD's ping button gets `/as/pong` from the SC echo and shows the round-trip time. |

## 2. Install notes (do these first, with COBRA)
- **TouchDesigner 2025 Official**, the latest build from derivative.ca.
- **MediaPipe plugin:** download `release.zip` from GitHub releases (torinmb/mediapipe-touchdesigner) and copy its `toxes/` to `td/toxes/`.
- **SuperCollider 3.14.1** (macOS universal build) into `/Applications` (DEC-24; was 3.13.0).
- **sc3-plugins 3.13.0** (macOS universal): unzip into `~/Library/Application Support/SuperCollider/Extensions/SC3plugins`, then run `xattr -dr com.apple.quarantine ~/Library/Application\ Support/SuperCollider/Extensions/SC3plugins`.
- **Windows laptop** (optional): SC 3.14.1 installer (DEC-24); copy sc3-plugins into `%LOCALAPPDATA%\SuperCollider\Extensions`.
- **Python:** `python3.11 -m venv .venv && .venv/bin/pip install pytest numpy python-osc soundfile scipy librosa pyloudnorm`.

## 3. Tasks

### Task 0.1: Scaffold and Config
**Files:**
- Create: `pyproject.toml` (pytest: `testpaths=["tests"]`, `pythonpath=["td/python","."]`), `.gitignore`, `CLAUDE.md` (copy from pack)
- Create: `td/python/airstrings/__init__.py`, `td/python/airstrings/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `airstrings.__version__ == "0.1.0"`; `airstrings.config.Config` (frozen dataclass); `airstrings.config.DEFAULT`.

- [ ] **Step 1: Write the failing tests.**
```python
from dataclasses import FrozenInstanceError
import pathlib, re, pytest
import airstrings
from airstrings.config import DEFAULT, Config

def test_version_string():
    assert airstrings.__version__ == "0.1.0"

def test_config_defaults_match_appendix_c():
    assert DEFAULT.catch_radius == 0.010
    assert DEFAULT.release_displacement == 0.030
    assert DEFAULT.pitch_ref_midi_at_full_width == 38.97
    assert DEFAULT.scale_steps == (0, 2, 3, 7, 8)
    assert (DEFAULT.midi_min, DEFAULT.midi_max) == (39, 92)
    assert DEFAULT.pinch_on_ratio < DEFAULT.pinch_off_ratio
    assert DEFAULT.max_strings == 24 and DEFAULT.l_min == 0.04
    assert DEFAULT.tempo_bpm == 150 and DEFAULT.open_ext_min == 0.92
    assert (DEFAULT.whammy_min_st, DEFAULT.whammy_max_st) == (-12, 2)
    assert DEFAULT.pinch_index_ext_min == 0.45

def test_config_is_frozen():
    with pytest.raises(FrozenInstanceError):
        DEFAULT.catch_radius = 1.0

def test_core_has_no_td_imports():
    root = pathlib.Path("td/python/airstrings")
    for f in root.glob("*.py"):
        if f.name == "td_adapter.py":
            continue
        assert not re.search(r"^\s*(import td|from td\b)", f.read_text(), re.M), f
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_config.py -q`. Expected: FAIL (module not found).
- [ ] **Step 3:** Implement `Config` with every Appendix C field: C.1–C.4, C.6 and C.7 in TD units, including `pan_send_eps`, `pan_width`, `dt_min`, `pluck_while_grabbed`, `mute_release`, `fps_target`, the pose thresholds, the expression mappings and `tempo_bpm`, plus `sclang_path: str = ""` (empty means auto-detect). Use tuples for sequences, a tuple of (finger, value) pairs for `nominal_reach` (so the dataclass stays frozen and hashable), and hex strings for colours.
- [ ] **Step 4:** Run `.venv/bin/pytest -q`. Expected: 4 passed.
- [ ] **Step 5:** Commit: `git commit -am "chore: scaffold repo, Config with Appendix C defaults"`.

### Task 0.2: SuperCollider doctor
**Files:**
- Create: `sc/tests/doctor.scd` (argv[0] = output WAV path), `tools/sc_paths.py`, `tools/doctor.py`
- Test: `tests/test_doctor_sc.py`

**Interfaces:**
- Produces: `tools.sc_paths.find_sclang() -> pathlib.Path` (env `SCLANG` first, then the platform default; raises `FileNotFoundError` listing every path tried); `tools.sc_paths.run_sclang(script, *args, timeout=120) -> subprocess.CompletedProcess`.
- `doctor.scd` prints `DOCTOR_CLASSES_OK` if every class in `[\DWGPlucked2, \JPverb, \BHiPass4, \BLowPass4, \BPeakEQ, \BBandPass, \DetectSilence, \RandID]` resolves with `.asClass.notNil`; otherwise it prints `DOCTOR_CLASS_MISSING <name>` for each missing one. It then renders 1 s NRT of one `DWGPlucked2` pluck (control-rate freq 261.63, excitation burst) to `thisProcess.argv[0]` with `Score.recordNRT`, prints `DOCTOR_RENDER_DONE` in the completion action, and calls `0.exit` (sclang otherwise keeps running). See `reference/sc_spike/` for a working NRT pattern.
- Create an empty `tools/__init__.py` so `tools.*` imports from tests.

- [ ] **Step 1: Write the failing test.**
```python
import soundfile as sf, numpy as np
from tools.sc_paths import run_sclang

def test_sc_renders_nonsilent_pluck(tmp_path):
    out = tmp_path / "doctor.wav"
    r = run_sclang("sc/tests/doctor.scd", str(out))
    assert "DOCTOR_CLASSES_OK" in r.stdout and "DOCTOR_RENDER_DONE" in r.stdout
    x, sr = sf.read(out)
    assert sr == 48000 and np.isfinite(x).all() and np.abs(x).max() > 0.01
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_doctor_sc.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement the three files. `doctor.py` prints a PASS/FAIL table (packages, sclang path, `SC version`, classes, render, OSC ping from Task 0.3) and, on a silent render, prints the `xattr` fix.
- [ ] **Step 4:** Run the test (PASS), then `.venv/bin/python tools/doctor.py`. Expected: every row PASS except OSC (added next).
- [ ] **Step 5:** Commit: `feat(tools): SuperCollider doctor with NRT render check`.

### Task 0.3: OSC round trip
**Files:**
- Create: `sc/tools/echo.scd`, `tools/osc_ping.py`
- Test: `tests/test_osc_roundtrip.py`

**Interfaces:**
- `echo.scd`: `OSCdef(\asPing, { |msg, time, addr| NetAddr(addr.ip, 7401).sendMsg('/as/pong', msg[1]) }, '/as/ping')`; prints `ECHO_READY`.
- `tools.osc_ping.ping(n=50, host="127.0.0.1", port=57120, reply_port=7401, timeout=1.0) -> dict` with keys `avg_ms`, `p95_ms`, `lost`.

- [ ] **Step 1: Write the failing test** (it starts the echo with `subprocess.Popen` via `find_sclang()`, waits for `ECHO_READY` with a 30 s timeout, and always kills it in `finally`):
```python
def test_ping_roundtrip_under_5ms(echo_server):
    r = ping(n=50)
    assert r["lost"] == 0 and r["avg_ms"] < 5.0 and r["p95_ms"] < 10.0
```
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Implement `echo.scd`, `osc_ping.py` and the `echo_server` fixture in `tests/conftest.py`. Add the OSC row to `doctor.py`.
- [ ] **Step 4:** Run `.venv/bin/pytest -q` and `tools/doctor.py`. Expected: all PASS.
- [ ] **Step 5:** Commit: `feat(tools): OSC ping/pong round trip`.

### Task 0.4: TouchDesigner skeleton (via the TD MCP server)
**Files:** `td/AirStrings.toe`, `td/toxes/*` (plugin)

**Network to create** (names are exact, under `/project1`):
| Path | Type | Settings |
|---|---|---|
| `input` | Base COMP | contains the MediaPipe COMP (external tox `td/toxes/MediaPipe.tox`) and the plugin's hand-tracking tox, wired as the plugin docs show. Only the hand model on, max 2 hands, flip ON, 1280×720. |
| `core/startup` | Execute DAT | `onStart`: insert `project.folder + '/python'` into `sys.path`, `import airstrings`, `debug('airstrings', airstrings.__version__)` |
| `io/osc_out` | OSC Out DAT | address 127.0.0.1, port 57120 |
| `io/osc_in` | OSC In DAT | port 7401; callbacks DAT appends to `io/osc_log` (Table DAT: time, address, args) |
| `debug/ping` | Button COMP | on press: `op('/project1/io/osc_out').sendOSC('/as/ping', [seq])`; RTT computed when `/as/pong seq` arrives; shown in `debug/rtt` (Text TOP) |
| `debug/perform` | Perform CHOP | fps, msec, droppedframes |
| `out_window` | Window COMP | 1280×720 (used later) |

- [ ] **Step 1:** Create the network with the MCP tools. After each component, query cook errors and expect none.
- [ ] **Step 2:** Verify that the textport shows `airstrings 0.1.0` after re-opening the .toe.
- [ ] **Step 3:** With `sc/tools/echo.scd` running, press `debug/ping` 20 times. Expected: RTT < 5 ms average, logged in `io/osc_log`.
- [ ] **Step 4:** Measure the landmark update rate (count value changes of one landmark channel over 10 s) and the TD fps from `debug/perform`. Expected: ≥ 25 Hz tracking, ≥ 55 fps.
- [ ] **Step 5:** Save. Screenshot the MediaPipe preview with landmarks and the Perform CHOP to `docs/gates/G0/`. Commit: `feat(td): project skeleton with MediaPipe, Python path, OSC io`.

### Task 0.5: Gate G0 report
- [ ] Write `docs/gates/G0/GATE_REPORT.md` using the table in §4, attach evidence and ask COBRA to sign off.

## 4. Gate G0 (all must pass)
| Check | How | Pass |
|---|---|---|
| Unit tests | `.venv/bin/pytest -q` | all green |
| Doctor | `.venv/bin/python tools/doctor.py > docs/gates/G0/doctor.txt` | every row PASS |
| Versions | doctor output + TD About box | TD ≥ 2025.32460; SC 3.14.1 or later 3.14.x (DEC-24); sc3-plugins 3.13.0; all eight classes present |
| OSC (Python) | doctor | avg < 5 ms, p95 < 10 ms, 0 lost |
| OSC (TD) | `debug/ping` × 20 | avg < 5 ms |
| Tracking | screenshot + update-rate measurement | both hands tracked, landmarks drawn, ≥ 25 Hz |
| TD performance | Perform CHOP with MediaPipe on | ≥ 55 fps at 1280×720 |
| Python path | textport | `airstrings 0.1.0` printed on open |
| Sign-off | COBRA | signed in GATE_REPORT.md |

## 5. References
- Brief §3 (versions), §4 (architecture): [REF-D01](../refs/diagrams/REF-D01_architecture.png)
- MediaPipe overlay look for later: [REF-V08](../refs/video/REF-V08_hand_overlay_style.png)

## 6. Risks
| Risk | Mitigation |
|---|---|
| sc3-plugins don't load on SC 3.14.x | Checked in G1 (DEC-24): sc3-plugins 3.13.0 load and pass on 3.14.1; the plugin interface did not change. |
| MediaPipe can't get 60 fps from the camera | Accept 30 fps (latency +15 ms); record the actual rate in the report. |
| TD Python can't find the package | `core/startup` must run on start; check `project.folder` points at `td/`. |

## 7. Definition of done
Gate G0 table is all PASS, the evidence is committed, and COBRA has signed off.
