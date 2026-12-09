"""Play a test phrase (tests/fixtures/phrases/*.json) at a live engine over OSC protocol v2, with the phrase's timing.
Like TD (DEC-23), every event goes in a bundle stamped with its time and leaves OSC_LATENCY_MS ahead of it, so the
engine plays it exactly then, whatever the send and command-path delays up to that latency.

    .venv/bin/python tools/osc_phrase.py tests/fixtures/phrases/audition.json [--preset electric_B_per_string]
"""
import argparse
import json
import pathlib
import sys
import time

from pythonosc.osc_bundle_builder import OscBundleBuilder
from pythonosc.osc_message_builder import OscMessageBuilder
from pythonosc.udp_client import SimpleUDPClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "td" / "python"))

from airstrings.config import DEFAULT  # noqa: E402

LATENCY = DEFAULT.osc_latency_ms / 1000

# phrase op -> (Appendix B address, the event's fields in argument order)
OPS = {
    "new": ("/as/string/new", ("string", "midi", "pan", "length")),
    "tune": ("/as/string/tune", ("string", "midi")),
    "pan": ("/as/string/pan", ("string", "pan")),
    "pluck": ("/as/string/pluck", ("string", "pos", "force")),
    "mute": ("/as/string/mute", ("string", "release")),
    "free": ("/as/string/free", ("string",)),
    "bend": ("/as/bend", ("st",)),
    "growl": ("/as/growl", ("depth", "w")),
    "wobble": ("/as/wobble", ("on", "div")),
    "tempo": ("/as/tempo", ("bpm",)),
}
INT_FIELDS = {"string", "on", "div"}
DEFAULTS = {"length": 0.0}   # phrases carry no string length; it is informational in Appendix B


def message(event):
    """-> (address, args). Phrases number strings from 0 (the NRT renderer seeds by that id); Appendix B ids are
    positive, so the OSC id is the phrase id + 1."""
    address, fields = OPS[event["op"]]
    args = [int(event[f]) if f in INT_FIELDS else float(event.get(f, DEFAULTS.get(f))) for f in fields]
    if fields[0] == "string":
        args[0] += 1
    return address, args


def bundle(stamp, address, args):
    """One message in an OSC bundle stamped `stamp` (seconds since the epoch, as time.time())."""
    m = OscMessageBuilder(address)
    for a in args:
        m.add_arg(a)
    b = OscBundleBuilder(stamp)
    b.add_content(m.build())
    return b.build()


def play(phrase_json, host="127.0.0.1", port=57120, preset=None, start=None, latency=LATENCY):
    """Play the phrase so that its t = 0 sounds at `start` (seconds since the epoch; default `latency` from now): each
    event leaves `latency` before its time, stamped with its time. Waits out the phrase's duration.
    -> [(t, address, ms the send left late)]; the stamp hides lateness up to `latency`."""
    phrase = json.loads(pathlib.Path(phrase_json).read_text())
    client = SimpleUDPClient(host, port)
    if preset:
        client.send_message("/as/preset", preset)
    start = time.time() + latency if start is None else start
    log = []
    for event in sorted(phrase["events"], key=lambda e: e["t"]):
        due = start + event["t"]
        while (wait := due - latency - time.time()) > 0:
            time.sleep(wait)
        address, args = message(event)
        client.send(bundle(due, address, args))
        log.append((event["t"], address, (time.time() - due + latency) * 1000))
    time.sleep(max(0.0, start + phrase["duration"] - time.time()))
    return log


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phrase")
    ap.add_argument("--preset")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=57120)
    ap.add_argument("--latency-ms", type=float, default=DEFAULT.osc_latency_ms)
    a = ap.parse_args()
    play(a.phrase, a.host, a.port, a.preset, latency=a.latency_ms / 1000)
