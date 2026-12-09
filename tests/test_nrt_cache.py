"""tools/nrt.py's render cache: a key that changes whenever the sound could."""
from tools import nrt, sc_paths


def test_render_cache_key_includes_sc_version(monkeypatch):
    """DEC-24 moved SC 3.13.0 -> 3.14.1, which renders slightly differently: old renders must not be reused."""
    monkeypatch.setattr(sc_paths, "sc_version", lambda: "3.13.0")
    old = nrt.engine_hash()
    monkeypatch.setattr(sc_paths, "sc_version", lambda: "3.14.1")
    assert nrt.engine_hash() != old


def test_sc_version_reads_the_app_bundle():
    v = sc_paths.sc_version()
    assert v.count(".") == 2 and v.split(".")[0] == "3", v
