import hashlib
import pathlib

import pytest
import soundfile as sf

from tools.sc_paths import run_sclang

ROOT = pathlib.Path(__file__).resolve().parents[2]
ENGINE = ROOT / "sc" / "engine"
RENDERER = ROOT / "sc" / "tests" / "render_phrase.scd"
PHRASES = ROOT / "tests" / "fixtures" / "phrases"
RENDERS = ROOT / "out" / "renders"
TEST_SEED = 20261209


def engine_hash():
    """Renders are reused until the engine or the renderer changes."""
    h = hashlib.sha1()
    for f in (ENGINE / "config.scd", ENGINE / "presets.scd", ENGINE / "synthdefs.scd", RENDERER):
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


@pytest.fixture(scope="session")
def render():
    """render(preset, variant, phrase, seed) -> float array (samples, channels) at 48 kHz, cached in out/renders."""
    tag = engine_hash()
    RENDERS.mkdir(parents=True, exist_ok=True)

    def _render(preset, variant, phrase, seed=TEST_SEED):
        out = RENDERS / f"{preset}_{variant}_{phrase}_{seed}_{tag}.wav"
        if not out.exists():
            tmp = out.with_suffix(".part.wav")  # a killed render never leaves a half file under the cached name
            r = run_sclang(RENDERER, preset, variant, PHRASES / f"{phrase}.json", tmp, seed, timeout=600)
            if "RENDER_DONE" not in r.stdout or not tmp.exists():
                raise RuntimeError(f"render {out.name} failed:\n" + "\n".join(r.stdout.splitlines()[-30:]))
            tmp.rename(out)
        x, sr = sf.read(out, always_2d=True)
        assert sr == 48000
        return x

    return _render
