"""Review Focus 3 and 4: the engine's ports and a clean shutdown. No module-wide engine here, so 57120 is free."""
import os
import socket
import subprocess

from tests.sc.conftest import ENGINE, Engine
from tools.sc_paths import find_sclang


def test_engine_refuses_wrong_port():                                  # RF3: another sclang holds 57120
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as hog:
        hog.bind(("127.0.0.1", 57120))
        r = subprocess.run([str(find_sclang()), str(ENGINE / "main.scd")], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors="replace", timeout=60,
                           env={**os.environ, "AS_TEST": "1"})
    assert "AS_ENGINE_WRONG_PORT" in r.stdout and r.returncode == 1


def test_engine_boots_twice():                                         # RF4: quit leaves no scsynth behind
    for _ in range(2):
        e = Engine()
        try:
            assert e.request("/as/hello", 1, reply="/as/ready", timeout=2)[0] == 1
        finally:
            e.close()
        assert e.proc.returncode == 0
