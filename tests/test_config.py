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
    assert DEFAULT.camera_on_at_start is False
    assert DEFAULT.osc_latency_ms == 30          # DEC-23
    assert (DEFAULT.bone_width, DEFAULT.joint_radius, DEFAULT.ring_radius, DEFAULT.ring_stroke) == (3.0, 4.0, 9.0, 2.0)

def test_config_is_frozen():
    with pytest.raises(FrozenInstanceError):
        DEFAULT.catch_radius = 1.0

def test_core_has_no_td_imports():
    root = pathlib.Path("td/python/airstrings")
    for f in root.glob("*.py"):
        if f.name == "td_adapter.py":
            continue
        assert not re.search(r"^\s*(import td|from td\b)", f.read_text(), re.M), f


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
    assert len(names) == 104  # C.1 8, C.2 9, C.3 6, C.4 11, C.6 39, C.7 31
    assert [n for n in names if not hasattr(DEFAULT, n.lower())] == []
