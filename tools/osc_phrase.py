"""Play a test phrase (tests/fixtures/phrases/*.json) at a live engine over OSC protocol v1, with the phrase's timing.

    .venv/bin/python tools/osc_phrase.py tests/fixtures/phrases/audition.json [--preset electric_B_per_string]
"""
import argparse
import json
import pathlib
import time

from pythonosc.udp_client import SimpleUDPClient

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
    address, fields = OPS[event["op"]]
    return address, [int(event[f]) if f in INT_FIELDS else float(event.get(f, DEFAULTS.get(f))) for f in fields]


def play(phrase_json, host="127.0.0.1", port=57120, preset=None):
    """Send every event at its phrase time (seconds from the call), then wait out the phrase's duration."""
    phrase = json.loads(pathlib.Path(phrase_json).read_text())
    client = SimpleUDPClient(host, port)
    if preset:
        client.send_message("/as/preset", preset)
    start = time.monotonic()
    for event in sorted(phrase["events"], key=lambda e: e["t"]):
        delay = start + event["t"] - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        address, args = message(event)
        client.send_message(address, args)
    time.sleep(max(0.0, start + phrase["duration"] - time.monotonic()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phrase")
    ap.add_argument("--preset")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=57120)
    a = ap.parse_args()
    play(a.phrase, a.host, a.port, a.preset)
