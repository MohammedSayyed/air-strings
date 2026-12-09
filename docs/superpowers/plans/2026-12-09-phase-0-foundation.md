# Phase 0 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A repo and toolchain where TouchDesigner, the MediaPipe plugin, SuperCollider (with sc3-plugins), the Python test suite and OSC all work and are proven by one `doctor` command.

**Architecture:** A pure-Python `Config` and three small tools (`sc_paths`, `osc_ping`, `doctor`) tested with pytest. Two sclang scripts: a class check with a 1 s NRT render, and an OSC echo. A thin TouchDesigner skeleton (`input`, `core`, `io`, `debug`, `out_window`) built through the TouchDesigner MCP server.

**Tech Stack:** TouchDesigner 2025.33230 · MediaPipe TD plugin v0.6.1 · SuperCollider 3.13.0 + sc3-plugins 3.13.0 · Python 3.11.18 venv (pytest, numpy, python-osc, soundfile, scipy, librosa, pyloudnorm).

**Spec:** `docs/prd/01_PHASE_0_FOUNDATION.md`, read with `docs/prd/00_MASTER_BRIEF.md`, Appendix B (ports) and Appendix C (Config names).

## Already done (PRD §2, 2026-12-09)
- [x] TouchDesigner 2025.33230 is installed (the minimum is 2025.32460). The MCP component is connected: API 1.6.0, server 2.2.0. API 1.6.1 is available and optional.
- [x] SuperCollider 3.13.0 universal is in `/Applications/SuperCollider.app`. It is notarized, and `sclang -v` runs on macOS 26.7.3.
- [x] sc3-plugins 3.13.0 universal is in `~/Library/Application Support/SuperCollider/Extensions/SC3plugins`. The plugins are signed, and the quarantine attribute is cleared.
- [x] Python 3.11.18 (Homebrew) is at `/opt/homebrew/bin/python3.11`. TD 2025 also bundles Python 3.11.
- [x] MediaPipe plugin v0.6.1 `release.zip` (sha256 `426f2b4e879ac4ed78aa94690c10c29122660a92e622f8f312caa98436568da7`) is downloaded to the scratchpad but not copied yet.
- [x] The PRD pack's contents (`CLAUDE.md`, `README.md`, `docs/`, `reference/`) are moved to the repo root, as the pack README says.

## Global Constraints
- Versions follow brief §3. TD must be ≥ 2025.32460. Use SC 3.13.0 + sc3-plugins 3.13.0 (DEC-08). SC 3.14.x is allowed only if the doctor passes.
- **MediaPipe plugin = torinmb/mediapipe-touchdesigner v0.6.1.** The brief asks for the latest `release.zip`; v0.5.x was the latest when the brief was written. Configure it for hand tracking only, max 2 hands, flip ON, 1280×720, target 60 fps. Leave **Lock Handedness OFF**, because hand identity belongs to our core (brief §11.1).
- `airstrings` imports stdlib + numpy only. Only `td_adapter.py` may touch TD. The core never reads a clock.
- Ports: TD → SC is 127.0.0.1:57120; SC → TD is 7401.
- No magic numbers in TD or SC code. Tunables come from `Config` (names per Appendix C). Protocol ports are not tunables.
- Write tests first. Each task ends in one commit with the PRD's message plus the `Co-Authored-By` line. Work happens on branch `phase-0-foundation`. `main` has no commits yet, and it is created from this branch when COBRA signs G0.
- Evidence goes in `docs/gates/G0/`.
- The MediaPipe plugin toxes stay out of git: `MediaPipe.tox` is 187 MB, over GitHub's 100 MB limit. `td/toxes/README.md` says how to get them.

## Review Focus
1. **sclang is missing, or sits outside PATH and the default folder.** `find_sclang` must list every path it tried and say how to set `SCLANG`. Test: `test_find_sclang_lists_paths_tried` (Task 2).
2. **Gatekeeper blocks sc3-plugins.** The class resolves in sclang, but scsynth logs "not installed" or renders silence. The doctor must FAIL and print the `xattr` fix. Test: `test_render_verdict_flags_not_installed_and_silence` (Task 2). If sc3-plugins is missing entirely, `doctor.scd` must still finish, so it looks the class up at runtime (`\DWGPlucked2.asClass`). A compile-time reference would be a parse error, and sclang would hang until the timeout.
3. **Port 57120 is taken**, e.g. the SC IDE is open. sclang then silently takes 57121, and every ping is lost with no explanation. `echo.scd` must print `ECHO_WRONG_PORT <port>` and exit. Test: `test_echo_refuses_wrong_port` (Task 3).
4. **Port 7401 is taken**, e.g. TD's `io/osc_in` is listening while pytest or the doctor runs. `ping` must raise an error that names the port and TD, rather than report 100 % loss. With no echo running at all, it must count the loss and return, never hang. Tests: `test_ping_explains_busy_reply_port` and `test_ping_counts_loss_without_echo` (Task 3).
5. **The webcam is busy in another app.** MediaPipe shows no frames, so the landmark update rate is 0 Hz and the G0 tracking row must FAIL. This is a live check (Task 4, step 6).

## File map
| File | Responsibility |
|---|---|
| `.gitignore`, `pyproject.toml` | ignore rules (P0-R01); pytest paths |
| `td/python/airstrings/__init__.py`, `config.py` | `__version__`; frozen `Config` + `DEFAULT` |
| `sc/tests/doctor.scd` | class check + 1 s NRT `DWGPlucked2` render |
| `sc/tools/echo.scd` | `/as/ping` → `/as/pong` echo |
| `tools/__init__.py`, `tools/sc_paths.py` | find, run and spawn sclang |
| `tools/osc_ping.py` | OSC round-trip probe |
| `tools/doctor.py` | PASS/FAIL table; non-zero exit on any FAIL |
| `tests/conftest.py`, `tests/test_config.py`, `tests/test_doctor_sc.py`, `tests/test_osc_roundtrip.py` | tests |
| `td/AirStrings.toe`, `td/toxes/README.md` | TD skeleton; plugin fetch note |
| `docs/gates/G0/` | doctor.txt, pytest.txt, screenshots, measurements, GATE_REPORT.md |

---

### Task 1: Scaffold and Config (PRD 0.1)

**Files:**
- Create: `.gitignore`, `pyproject.toml`, `td/python/airstrings/__init__.py`, `td/python/airstrings/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `airstrings.__version__ == "0.1.0"`; `airstrings.config.Config` (frozen dataclass), `airstrings.config.DEFAULT = Config()`.

- [ ] **Step 0: Branch, venv, import commit.** Run `git switch -c phase-0-foundation`, then `/opt/homebrew/bin/python3.11 -m venv .venv && .venv/bin/pip install pytest numpy python-osc soundfile scipy librosa pyloudnorm`. Write `.gitignore` with: `.venv/` `__pycache__/` `.pytest_cache/` `.DS_Store` `td/Backup/` `out/` `*.wav` `!docs/refs/audio/*.wav` `td/toxes/MediaPipe.tox` `td/toxes/hand_tracking.tox` `touchdesigner-mcp-td/` (a local tool, not project source). Commit the unchanged pack plus this plan: `docs: import PRD pack rev 2 and Phase 0 plan`.
- [ ] **Step 1: Write the failing tests.** Add the PRD's four tests verbatim (`test_version_string`, `test_config_defaults_match_appendix_c`, `test_config_is_frozen`, `test_core_has_no_td_imports`), plus one test that pins P0-R03 ("every Appendix C name"):

```python
def appendix_c_names():
    text = pathlib.Path("docs/prd/APPENDIX_C_PARAMETERS.md").read_text(encoding="utf-8")
    names = []
    for sec in re.split(r"^## ", text, flags=re.M)[1:]:
        if sec.split()[0] not in ("C.1", "C.2", "C.3", "C.4", "C.6", "C.7"):
            continue
        for row in re.search(r"(?:^\|.*\n)+", sec, re.M).group(0).splitlines()[2:]:  # first table only
            cell = re.sub(r"\(.*?\)", "", row.split("|")[1]).strip()  # "MUTE_RELEASE (core)"
            first, *rest = [p.strip() for p in cell.split("/")]
            names.append(first)
            for short in rest:  # "RULER_OFFSET / DIVISIONS" -> RULER_DIVISIONS
                parts = short.split("_")
                names.append("_".join(first.split("_")[:-len(parts)] + parts))
    return names

def test_config_has_every_appendix_c_name():
    names = appendix_c_names()
    assert len(names) == 98  # C.1 7, C.2 9, C.3 6, C.4 11, C.6 35, C.7 30
    assert [n for n in names if not hasattr(DEFAULT, n.lower())] == []
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_config.py -q`. Expected: FAIL (`ModuleNotFoundError: airstrings`).
- [ ] **Step 3: Implement `Config`.** One frozen dataclass field per name in C.1–C.4, C.6 and C.7, lower-cased, with the appendix default, plus `sclang_path: str = ""`. Representation rules, which the implementer can't infer:
  - A short second name after a slash keeps the first name's prefix: `ruler_divisions`, `preview_gap`, `spark_drag`, `role_ring_width`, `beat_pulse_decay`, `horns_stay_curl_max`. Phase 4 already uses the last two in this form. `MUTE_RELEASE (core)` becomes `mute_release`.
  - Units stay as the appendix gives them. Pixel values are px at 1280 wide (`core_width` 2.5, `endpoint_ring_radius` 6.0, `preview_dash` 10.0, `preview_gap` 8.0, `role_ring_width` 4.0). `*_ms` fields are int ms. Percentages become fractions (`bg_brightness` −0.15, `bg_saturation` −0.20). `end_cap` is −0.012 (W, on the non-ruler side).
  - Ranges become `(min, max)` tuples: `spark_speed` (0.25, 0.8), `spark_life` (0.35, 0.9), `spark_color` ("#FFFFFF", "#FFF6C8").
  - Formulas become their constants, with a one-line comment giving the formula: `vis_freq_hz` = (8.0, 6.0, 0.6) for base + span·(1 − clamp(L/l_ref, 0, 1)); `vis_decay_tau` = (0.45, 0.45, 0.6) for base + span·clamp(L/l_ref, 0, 1); `spark_count` = (20, 40) for base + span·force.
  - Sequences become tuples: `scale_steps` (0, 2, 3, 7, 8); `palette` ("#FF4FD8", "#4FF6FF", "#D8FF4F"); `nominal_reach` (("index", 1.86), ("middle", 1.95), ("ring", 1.87), ("pinky", 1.64)); `role_colors` (("GROWL", "#4FF6FF"), ("WHAMMY", "#FF3B3B"), ("WOBBLE", "#FF4FD8"), ("HOLD", "#8A8A8A")).
  - `pyproject.toml` contains only `[tool.pytest.ini_options]` with `testpaths = ["tests"]` and `pythonpath = ["td/python", "."]`.
- [ ] **Step 4:** Run `.venv/bin/pytest -q`. Expected: 5 passed.
- [ ] **Step 5:** Commit: `chore: scaffold repo, Config with Appendix C defaults`.

### Task 2: SuperCollider doctor (PRD 0.2)

**Files:**
- Create: `sc/tests/doctor.scd`, `tools/__init__.py` (empty), `tools/sc_paths.py`, `tools/doctor.py`
- Test: `tests/test_doctor_sc.py`

**Interfaces:**
- Produces: `tools.sc_paths.DEFAULT_PATHS: list[pathlib.Path]` (platform defaults, monkeypatchable); `find_sclang() -> pathlib.Path`; `run_sclang(script, *args, timeout=120) -> subprocess.CompletedProcess` (text, with stderr merged into stdout).
- Produces: `tools.doctor.render_verdict(stdout: str, wav: pathlib.Path) -> tuple[bool, str]`; `classes_verdict(stdout: str) -> tuple[bool, str]`; `XATTR_FIX: str`; `main() -> int`.
- `doctor.scd` prints `DOCTOR_SC_VERSION <Main.version>`; then `DOCTOR_CLASSES_OK`, or one `DOCTOR_CLASS_MISSING <name>` per missing class; then `DOCTOR_RENDER_DONE` in the NRT completion action. It exits 0 after rendering. It exits 1 without rendering when `DWGPlucked2` is missing.

- [ ] **Step 1: Write the failing tests.**

```python
def test_sc_renders_nonsilent_pluck(tmp_path):  # PRD, verbatim
    out = tmp_path / "doctor.wav"
    r = run_sclang("sc/tests/doctor.scd", str(out))
    assert "DOCTOR_CLASSES_OK" in r.stdout and "DOCTOR_RENDER_DONE" in r.stdout
    x, sr = sf.read(out)
    assert sr == 48000 and np.isfinite(x).all() and np.abs(x).max() > 0.01

def test_find_sclang_lists_paths_tried(monkeypatch, tmp_path):
    monkeypatch.setenv("SCLANG", str(tmp_path / "nope"))
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(sc_paths, "DEFAULT_PATHS", [tmp_path / "missing"])
    with pytest.raises(FileNotFoundError) as e:
        sc_paths.find_sclang()
    msg = str(e.value)
    assert str(tmp_path / "nope") in msg and str(tmp_path / "missing") in msg and "SCLANG=" in msg

def test_render_verdict_flags_not_installed_and_silence(tmp_path):
    loud, silent = tmp_path / "loud.wav", tmp_path / "silent.wav"
    sf.write(loud, np.full((4800, 2), 0.5), 48000)
    sf.write(silent, np.zeros((4800, 2)), 48000)
    assert render_verdict("DOCTOR_RENDER_DONE", loud)[0]
    ok, why = render_verdict("DOCTOR_RENDER_DONE", silent)
    assert not ok and "xattr" in why
    ok, why = render_verdict("UGen 'DWGPlucked2' not installed.\nDOCTOR_RENDER_DONE", loud)
    assert not ok and "xattr" in why
    assert not render_verdict("", loud)[0]  # render never finished

def test_classes_verdict_names_missing():
    ok, why = classes_verdict("DOCTOR_CLASS_MISSING DWGPlucked2\nDOCTOR_CLASS_MISSING JPverb\n")
    assert not ok and "DWGPlucked2" in why and "JPverb" in why
    assert classes_verdict("DOCTOR_CLASSES_OK\n")[0]
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_doctor_sc.py -q`. Expected: FAIL (`ModuleNotFoundError: tools.sc_paths`).
- [ ] **Step 3: Implement.**
  - `find_sclang`: try `$SCLANG`, then `shutil.which("sclang")`, then `DEFAULT_PATHS`, and return the first existing file. `DEFAULT_PATHS` covers macOS (`/Applications/SuperCollider.app/Contents/MacOS/sclang`, then `~/Applications/…`), Windows (glob `C:/Program Files/SuperCollider*/sclang.exe`) and Linux (`/usr/bin/sclang`, `/usr/local/bin/sclang`). Otherwise raise `FileNotFoundError("sclang not found. Looked in: … Set SCLANG=/full/path/to/sclang")`, naming every path tried.
  - `doctor.scd`: put every `var` first (sclang requires it). Look the UGen up at runtime, so a missing sc3-plugins install prints `DOCTOR_CLASS_MISSING` instead of failing to compile:

```supercollider
(
var names = [\DWGPlucked2, \JPverb, \BHiPass4, \BLowPass4, \BPeakEQ, \BBandPass, \DetectSilence, \RandID];
var missing = names.reject { |n| n.asClass.notNil }, def;
"DOCTOR_SC_VERSION %".format(Main.version).postln;
if(missing.isEmpty) { "DOCTOR_CLASSES_OK".postln } { missing.do { |n| "DOCTOR_CLASS_MISSING %".format(n).postln } };
if(\DWGPlucked2.asClass.isNil) { 1.exit };
def = SynthDef(\doctorPluck, { |out = 0|
	var inp = WhiteNoise.ar * EnvGen.ar(Env.perc(0.0002, 0.0013));  // 1.5 ms excitation burst
	Out.ar(out, \DWGPlucked2.asClass.ar(\freq.kr(261.63), 1, 1, 0.15, 1, 8, inp) ! 2)  // control-rate freq
});
Score([[0, ['/d_recv', def.asBytes]], [0, ['/s_new', \doctorPluck, 1000, 0, 0]], [1, ['/c_set', 0, 0]]])
	.recordNRT(nil, thisProcess.argv[0], headerFormat: "WAV", sampleFormat: "float",
		options: ServerOptions.new.numOutputBusChannels_(2).sampleRate_(48000), duration: 1,
		action: { "DOCTOR_RENDER_DONE".postln; 0.exit });
)
```
  - `render_verdict`: FAIL if `DOCTOR_RENDER_DONE` is missing, if the output contains "not installed", or if the WAV is missing, non-finite or peaks ≤ 0.01. The last two cases append `XATTR_FIX` (`xattr -dr com.apple.quarantine ~/Library/Application\ Support/SuperCollider/Extensions/SC3plugins`).
  - `doctor.main()` prints a `| Check | Result | Detail |` table. Packages: `importlib.util.find_spec` for `pytest numpy pythonosc soundfile scipy librosa pyloudnorm`. Then sclang path, SC version, classes and render, all from one `doctor.scd` run into a temp dir. The version row passes on 3.13.x, and on 3.14.x only when the render row passed (brief §3). Return 1 if any row FAILs, and run `sys.exit(main())` under `__main__`.
- [ ] **Step 4:** Run `.venv/bin/pytest tests/test_doctor_sc.py -q` and expect 4 passed. Then run `.venv/bin/python tools/doctor.py` and expect every row PASS.
- [ ] **Step 5:** Commit: `feat(tools): SuperCollider doctor with NRT render check`.

### Task 3: OSC round trip (PRD 0.3)

**Files:**
- Create: `sc/tools/echo.scd`, `tools/osc_ping.py`, `tests/conftest.py`, `tests/test_osc_roundtrip.py`
- Modify: `tools/sc_paths.py` (add `spawn_sclang`), `tools/doctor.py` (add the OSC row)

**Interfaces:**
- Consumes: `find_sclang()` (Task 2).
- Produces: `tools.sc_paths.spawn_sclang(script, *args, ready: str, timeout: float = 30.0) -> subprocess.Popen`. It returns once `ready` appears in sclang's output. A daemon thread keeps draining stdout. If sclang exits or times out first, it kills sclang and raises `RuntimeError` with the last 30 output lines.
- Produces: `tools.osc_ping.ping(n=50, host="127.0.0.1", port=57120, reply_port=7401, timeout=1.0) -> dict` with keys `avg_ms`, `p95_ms`, `lost`. If every ping is lost, `avg_ms` = `p95_ms` = `inf`.
- `echo.scd [reply_port]`: the reply port defaults to 7401, as in Appendix B. **One small addition to the PRD:** the optional argument lets pytest run while TouchDesigner's `io/osc_in` holds 7401. The doctor still tests the real 7401. If `NetAddr.langPort != 57120`, the script prints `ECHO_WRONG_PORT <port>` and exits 1. Otherwise it registers the PRD's `OSCdef(\asPing, …)` replying `/as/pong msg[1]` to `NetAddr(addr.ip, reply_port)` and prints `ECHO_READY`.

- [ ] **Step 1: Write the failing tests.** `conftest.py` holds `free_udp_port() -> int`, which binds UDP port 0 and returns the port; the test module imports it with `from conftest import free_udp_port`. It also holds the `echo_server` fixture, which takes a free port, runs `spawn_sclang("sc/tools/echo.scd", str(port), ready="ECHO_READY")`, yields the port, and always kills sclang in `finally`.

```python
def test_ping_roundtrip_under_5ms(echo_server):  # PRD; reply port from the fixture
    r = ping(n=50, reply_port=echo_server)
    assert r["lost"] == 0 and r["avg_ms"] < 5.0 and r["p95_ms"] < 10.0

def test_ping_counts_loss_without_echo():
    r = ping(n=3, port=free_udp_port(), reply_port=free_udp_port(), timeout=0.1)
    assert r["lost"] == 3

def test_ping_explains_busy_reply_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        with pytest.raises(OSError, match="busy"):
            ping(n=1, reply_port=s.getsockname()[1], timeout=0.1)

def test_echo_refuses_wrong_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.bind(("", 57120))  # stands in for an open SC IDE
        except OSError:
            pass  # already held by something else: same condition
        with pytest.raises(RuntimeError, match="ECHO_WRONG_PORT"):
            spawn_sclang("sc/tools/echo.scd", ready="ECHO_READY")
```
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_osc_roundtrip.py -q`. Expected: FAIL (`ModuleNotFoundError: tools.osc_ping`).
- [ ] **Step 3: Implement.** `ping` uses one plain UDP socket bound to `("127.0.0.1", reply_port)`, without `SO_REUSE*`, so a held port fails loudly. If the bind fails, re-raise it as `OSError(f"reply port {reply_port} is busy: is TouchDesigner's io/osc_in (or an engine) listening? Close it and retry.")`. Messages are built and parsed with python-osc (`OscMessageBuilder` / `OscMessage`). Pings run in sequence, and each waits up to `timeout` for its own seq. `p95` comes from `numpy.percentile`. `tools/osc_ping.py` gets `if __name__ == "__main__": print(ping())`. The doctor's OSC row runs `spawn_sclang` on echo with the default 7401, then `ping(n=50)`. It passes when lost == 0, avg < 5 and p95 < 10. If the reply port is busy, the row FAILs with that message.
- [ ] **Step 4:** Run `.venv/bin/pytest -q` and `.venv/bin/python tools/doctor.py`. Expected: all pass, with TD's `io/osc_in` not running.
- [ ] **Step 5:** Commit: `feat(tools): OSC ping/pong round trip`.

### Task 4: TouchDesigner skeleton via the MCP server (PRD 0.4)

**Files:** `td/AirStrings.toe`, `td/toxes/README.md`, `td/toxes/{MediaPipe,hand_tracking}.tox` (git-ignored), `docs/gates/G0/*.png`, `docs/gates/G0/td_measurements.md`

**Needs COBRA:** save and close `eldritch_shield_phase5.1.toe`, which is open in TD now. Approve the camera permission if macOS asks. Hold both hands up during step 6.

- [ ] **Step 1:** Unzip `toxes/MediaPipe.tox` and `toxes/hand_tracking.tox` from the v0.6.1 `release.zip` into `td/toxes/`. Write `td/toxes/README.md`: plugin version, release URL, zip sha256, "not in git: copy these two files here".
- [ ] **Step 2:** Start a fresh TD with the MCP component at root (`/mcp_webserver_base`, outside `/project1`, as in COBRA's other projects), using the `touchdesigner:launch` skill. Save it immediately as `td/AirStrings.toe`, so `project.folder` is `td/`.
- [ ] **Step 3:** Build the PRD §3 Task 0.4 table under `/project1` with exact names. Read operator types and parameter names live from TD; don't recall them. After each component, run `get_td_node_errors` on it and expect none. Specifics the PRD leaves open:
  - `input`: `MediaPipe` is an external tox (`toxes/MediaPipe.tox`, external tox enabled, so the .toe doesn't embed 187 MB). `hand_tracking` is an external tox (`toxes/hand_tracking.tox`) wired as the plugin connects it. Hand tracking ON and every other model OFF; max hands 2; horizontal flip ON; resolution 1280×720; target frame rate 60; Lock Handedness OFF.
  - `io/osc_in` callbacks: append `[time, address, args]` to `io/osc_log`. On `/as/pong seq`, compute the RTT with `time.perf_counter()` against the send time `debug/ping` stored for that seq. Write "last / avg / n" into `debug/rtt`.
  - `debug/ping`: Button COMP plus a Panel Execute DAT (off→on) that sends `/as/ping [seq]` through `io/osc_out` and stores the seq and send time.
  - `out_window`: Window COMP 1280×720, not opened.
- [ ] **Step 4: Python path.** Save. Remove `airstrings` from `sys.modules` and `td/python` from `sys.path`, then reopen the .toe. Expected: `airstrings 0.1.0` in the textport (COBRA glances at it), and via MCP `sys.modules['airstrings'].__version__ == "0.1.0"`.
- [ ] **Step 5: OSC (TD).** Start `sclang sc/tools/echo.scd` in the background, then trigger `debug/ping` 20 times, spaced 10 frames apart with `run(..., delayFrames=…)`. Expected: avg < 5 ms, 20 rows in `io/osc_log`. **Caveat:** OSC In DAT callbacks run when the DAT cooks, so TD's figure may be bound to one frame (about 16 ms). If so, record both the TD number and the doctor's transport number, and raise it under "Questions for COBRA". Don't bend the measurement.
- [ ] **Step 6: Tracking rate and fps.** With both hands in view, count value changes of `h1` wrist x over 10 s, using a temporary Execute DAT (onFrameStart) that is deleted afterwards. Read the `debug/perform` fps over the same window. Expected: ≥ 25 Hz and ≥ 55 fps. 0 Hz means the webcam is busy or permission is missing, which is a FAIL. Write the numbers to `docs/gates/G0/td_measurements.md`.
- [ ] **Step 7:** Save. Write screenshots with `TOP.save()` into `docs/gates/G0/`: the MediaPipe preview with landmarks, the `debug/rtt` panel and the Perform CHOP values. Commit: `feat(td): project skeleton with MediaPipe, Python path, OSC io`.

### Task 5: Gate G0 report (PRD 0.5)

- [ ] **Step 1:** With TD closed (or `io/osc_in` inactive), run `.venv/bin/pytest -q > docs/gates/G0/pytest.txt` and `.venv/bin/python tools/doctor.py > docs/gates/G0/doctor.txt`. Expected: all green, and every doctor row PASS.
- [ ] **Step 2:** Write `docs/gates/G0/GATE_REPORT.md` from `docs/gates/GATE_REPORT_TEMPLATE.md`, with one row per PRD §4 check and its evidence file. The Versions row takes the SC version from the doctor and the TD build from `get_td_info` (099.2025.33230). Deviations: plugin v0.6.1, the echo's reply-port argument, plus anything found in Task 4. Questions for COBRA: TD's RTT figure if frame-bound, and the optional MCP 1.6.1 update.
- [ ] **Step 3:** Commit: `docs(gates): G0 report and evidence`. Ask COBRA to try it and sign off. On sign-off, create `main` from this branch.
