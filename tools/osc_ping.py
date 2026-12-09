"""OSC round-trip probe: /as/ping seq -> /as/pong seq (Appendix B). Run `python tools/osc_ping.py`."""

import socket
import time

import numpy as np
from pythonosc.osc_message import OscMessage, ParseError
from pythonosc.osc_message_builder import OscMessageBuilder


def ping(n=50, host="127.0.0.1", port=57120, reply_port=7401, timeout=1.0) -> dict:
    """Send n pings one after another; each waits up to `timeout` s for its own pong."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # no SO_REUSE*: a held port must fail loudly
    try:
        sock.bind(("127.0.0.1", reply_port))
    except OSError as e:
        sock.close()
        raise OSError(f"reply port {reply_port} is busy: is TouchDesigner's io/osc_in (or an engine) "
                      "listening? Close it and retry.") from e
    rtts = []
    with sock:
        for seq in range(n):
            msg = OscMessageBuilder("/as/ping")
            msg.add_arg(seq, "i")
            t0 = time.perf_counter()
            sock.sendto(msg.build().dgram, (host, port))
            while (left := t0 + timeout - time.perf_counter()) > 0:
                sock.settimeout(left)
                try:
                    data = sock.recv(1024)
                    reply = OscMessage(data)
                except (TimeoutError, ConnectionError):
                    break
                except ParseError:
                    continue
                if reply.address == "/as/pong" and reply.params[:1] == [seq]:
                    rtts.append((time.perf_counter() - t0) * 1000.0)
                    break
    if not rtts:
        return {"avg_ms": float("inf"), "p95_ms": float("inf"), "lost": n}
    return {"avg_ms": float(np.mean(rtts)), "p95_ms": float(np.percentile(rtts, 95)), "lost": n - len(rtts)}


if __name__ == "__main__":
    print(ping())
