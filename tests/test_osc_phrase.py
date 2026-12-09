"""tools/osc_phrase.py without an engine: how phrase events become protocol v2 messages."""
import json

from tools.nrt import PHRASES
from tools.osc_phrase import bundle, message


def test_phrase_string_ids_become_positive_osc_ids():
    """Phrases number strings from 0 (audition.json opens on string 0); Appendix B ids are positive, so the engine
    rejected string 0 and the audition's opening E♭2 never sounded live."""
    assert message({"op": "new", "string": 0, "midi": 39, "pan": 0.0}) == ("/as/string/new", [1, 39.0, 0.0, 0.0])
    assert message({"op": "pluck", "string": 0, "pos": 0.2, "force": 0.9})[1][0] == 1
    events = [e for p in PHRASES.glob("*.json") for e in json.loads(p.read_text())["events"] if "string" in e]
    assert min(message(e)[1][0] for e in events) >= 1


def test_bundle_is_stamped():
    b = bundle(1_800_000_000.25, "/as/string/pluck", [1, 0.2, 0.9])
    assert abs(b.timestamp - 1_800_000_000.25) < 1e-6
    assert b.num_contents == 1
    m = b.content(0)
    assert m.address == "/as/string/pluck" and m.params[0] == 1 and abs(m.params[1] - 0.2) < 1e-6
