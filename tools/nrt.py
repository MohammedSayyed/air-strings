"""Render test phrases in NRT with the engine's own builders (sc/tests/render_phrase.scd), cached in out/renders.

The cache key includes a hash of the engine and renderer files and the SuperCollider version, so any change re-renders."""
import hashlib
import pathlib

import soundfile as sf

from tools import sc_paths
from tools.sc_paths import run_sclang

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENGINE = ROOT / "sc" / "engine"
RENDERER = ROOT / "sc" / "tests" / "render_phrase.scd"
PHRASES = ROOT / "tests" / "fixtures" / "phrases"
RENDERS = ROOT / "out" / "renders"
TEST_SEED = 20261209   # Appendix C.5: base seed in tests


def engine_hash():
    """Engine and renderer files plus the SuperCollider version: a new SC renders differently (DEC-24)."""
    h = hashlib.sha1(sc_paths.sc_version().encode())
    for f in (ENGINE / "config.scd", ENGINE / "presets.scd", ENGINE / "synthdefs.scd", RENDERER):
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


def render(preset, variant, phrase, seed=TEST_SEED):
    """Float array (samples, channels) at 48 kHz of `phrase` (tests/fixtures/phrases/<phrase>.json)."""
    RENDERS.mkdir(parents=True, exist_ok=True)
    out = RENDERS / f"{preset}_{variant}_{phrase}_{seed}_{engine_hash()}.wav"
    if not out.exists():
        tmp = out.with_suffix(".part.wav")  # a killed render never leaves a half file under the cached name
        r = run_sclang(RENDERER, preset, variant, PHRASES / f"{phrase}.json", tmp, seed, timeout=600)
        if "RENDER_DONE" not in r.stdout or not tmp.exists():
            raise RuntimeError(f"render {out.name} failed:\n" + "\n".join(r.stdout.splitlines()[-30:]))
        tmp.rename(out)
    x, sr = sf.read(out, always_2d=True)
    assert sr == 48000
    return x
