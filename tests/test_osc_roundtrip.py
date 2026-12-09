import socket

import pytest

from conftest import free_udp_port
from tools.osc_ping import ping
from tools.sc_paths import spawn_sclang


def test_ping_roundtrip_under_5ms(echo_server):  # PRD; reply port from the fixture
    r = ping(n=50, reply_port=echo_server)
    assert r["lost"] == 0 and r["avg_ms"] < 5.0 and r["p95_ms"] < 10.0


def test_ping_counts_loss_without_echo():
    r = ping(n=3, port=free_udp_port(), reply_port=free_udp_port(), timeout=0.1)
    assert r["lost"] == 3


def test_ping_explains_busy_reply_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        with pytest.raises(OSError, match="busy"):
            ping(n=1, reply_port=s.getsockname()[1], timeout=0.1)


def test_echo_refuses_wrong_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.bind(("", 57120))  # stands in for an open SC IDE
        except OSError:
            pass  # already held by something else: same condition
        with pytest.raises(RuntimeError, match="ECHO_WRONG_PORT"):
            spawn_sclang("sc/tools/echo.scd", ready="ECHO_READY")
