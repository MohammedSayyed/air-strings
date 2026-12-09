import hashlib
import pathlib
import threading
import time

import pytest
import soundfile as sf
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer
from pythonosc.udp_client import SimpleUDPClient

from tests.conftest import free_udp_port
from tools.sc_paths import run_sclang, spawn_sclang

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


ENGINE_PORT = 57120          # Appendix B: TD -> SC
BOOT_TIMEOUT = 30.0
# Replies can lag by up to ~1.5 s on a loaded Mac (scsynth's command thread starves; G1 report). Tests check
# behaviour, not latency: they wait this long for a reply. Latency is measured separately, on a quiet machine.
REPLY_TIMEOUT = 15.0
ENGINE_LOG = ROOT / "out" / "engine.log"


class Engine:
    """A live engine (sc/engine/main.scd, AS_TEST=1) replying to a free port, so TD's 7401 is never needed."""

    def __init__(self):
        self.port = free_udp_port()
        self.msgs = []                       # (monotonic time, address, args), everything the engine sent us
        self.cv = threading.Condition()
        disp = Dispatcher()
        disp.set_default_handler(self._on_msg)
        self.server = ThreadingOSCUDPServer(("127.0.0.1", self.port), disp)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.client = SimpleUDPClient("127.0.0.1", ENGINE_PORT)
        self.proc = spawn_sclang(ENGINE / "main.scd", ready="AS_ENGINE_READY", timeout=BOOT_TIMEOUT,
                                 env={"AS_TEST": "1", "AS_REPLY_PORT": str(self.port)})
        self.rec_start = None

    def _on_msg(self, address, *args):
        with self.cv:
            self.msgs.append((time.monotonic(), address, list(args)))
            self.cv.notify_all()

    def send(self, address, *args):
        self.client.send_message(address, list(args))

    def mark(self):
        """Index to pass as `after`, taken before sending, so a fast reply is never missed."""
        with self.cv:
            return len(self.msgs)

    def wait(self, address, timeout=REPLY_TIMEOUT, after=None):
        """Args of the first message at `address` from index `after` on (default: from the last reset)."""
        start = self._base if after is None else after
        deadline = time.monotonic() + timeout
        with self.cv:
            while True:
                for _, a, args in self.msgs[start:]:
                    if a == address:
                        return args
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError(f"no {address} within {timeout} s; got {[m[1] for m in self.msgs[start:]][-10:]}")
                self.cv.wait(left)

    def request(self, address, *args, reply, timeout=REPLY_TIMEOUT):
        m = self.mark()
        self.send(address, *args)
        return self.wait(reply, timeout, after=m)

    def sync(self):
        """Return once scsynth has processed every command sent so far."""
        self.request("/as/test/sync", reply="/as/test/synced")

    def fx_until(self, pred, timeout=REPLY_TIMEOUT):
        """The first /as/fx_state [w_eff, depth, bend, beat] from now on for which pred(args) holds."""
        start = self.mark()
        deadline = time.monotonic() + timeout
        with self.cv:
            while True:
                for _, a, args in self.msgs[start:]:
                    if a == "/as/fx_state" and pred(args):
                        return args
                start = len(self.msgs)
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError(f"no matching /as/fx_state within {timeout} s")
                self.cv.wait(left)

    def collect(self, address, seconds):
        """[(t, args)] for messages at `address` arriving during the next `seconds`."""
        m = self.mark()
        time.sleep(seconds)
        with self.cv:
            return [(t, args) for t, a, args in self.msgs[m:] if a == address]

    def errors(self, after):
        with self.cv:
            return [args[0] for _, a, args in self.msgs[after:] if a == "/as/error"]

    def stats(self):
        """[avgCPU, peakCPU, voices, strings]"""
        return self.request("/as/stats?", reply="/as/stats")

    def record(self, path):
        self.rec_path = pathlib.Path(path)
        self.request("/as/test/record", str(path), reply="/as/test/recording", timeout=5)
        self.rec_start = time.monotonic()

    def now(self):
        """Seconds since the recording started."""
        return time.monotonic() - self.rec_start

    def stop(self):
        self.request("/as/test/stop", reply="/as/test/stopped", timeout=5)
        x, sr = sf.read(self.rec_path, always_2d=True)
        assert sr == 48000
        return x

    def reset(self):
        self.request("/as/test/reset", reply="/as/test/reset_done", timeout=5)
        with self.cv:
            self._base = len(self.msgs)

    def log(self):
        return "".join(self.proc.lines)

    def close(self):
        try:
            self.send("/as/test/quit")
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()        # last resort: may leave scsynth behind
            self.proc.wait()
        finally:
            ENGINE_LOG.parent.mkdir(parents=True, exist_ok=True)
            with ENGINE_LOG.open("a") as f:
                f.write(self.log())
            self.server.shutdown()
            self.server.server_close()

    _base = 0


@pytest.fixture(scope="module")
def engine():
    e = Engine()
    try:
        yield e
    finally:
        e.close()


@pytest.fixture
def fresh(engine):
    """The engine reset to its defaults (all strings freed, expression and params at defaults, preset B)."""
    engine.reset()
    return engine
