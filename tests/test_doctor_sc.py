import numpy as np
import pytest
import soundfile as sf

from tools import sc_paths
from tools.doctor import classes_verdict, render_verdict
from tools.sc_paths import run_sclang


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


def test_sc_render_loads_jpverb(tmp_path):
    """PRD: DWGPlucked2 and JPverb must load and render. A Gatekeeper-blocked plugin only shows
    when the render uses one of its UGens, so the doctor's graph must contain JPverb's too."""
    r = run_sclang("sc/tests/doctor.scd", str(tmp_path / "doctor.wav"))
    ugens = [line.split()[1:] for line in r.stdout.splitlines() if line.startswith("DOCTOR_RENDER_UGENS")]
    assert ugens and {"DWGPlucked2", "JPverbRaw"} <= set(ugens[0])
    assert "DOCTOR_RENDER_DONE" in r.stdout


def test_version_verdict_requires_3_14_1():                      # DEC-24: 3.13's scsynth starves its UDP thread
    from tools.doctor import version_verdict
    assert version_verdict("3.14.1")[0] and version_verdict("3.14.2")[0]
    ok, why = version_verdict("3.13.0")
    assert not ok and "3.14.1" in why and "DEC-24" in why
    assert not version_verdict("3.14.0")[0] and not version_verdict("unknown")[0]
