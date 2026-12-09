import socket

import pytest


def free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def echo_server():
    """sc/tools/echo.scd replying on a free port, so pytest never fights TD's io/osc_in for 7401."""
    from tools.sc_paths import spawn_sclang

    port = free_udp_port()
    proc = spawn_sclang("sc/tools/echo.scd", str(port), ready="ECHO_READY")
    try:
        yield port
    finally:
        proc.kill()
        proc.wait()
