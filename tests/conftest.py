"""Test-Infrastruktur für port-killer-mcp.py.

Ausführen:
    uv run --with pytest --with "mcp>=1.2,<2" pytest tests -q
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "port-killer-mcp.py"

LISTENER_CODE = """
import signal, socket, sys, time
if sys.argv[1] == "ignore-term":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen()
print(s.getsockname()[1], flush=True)
while True:
    time.sleep(1)
"""


@pytest.fixture(scope="session")
def pk():
    """Das Server-Skript als Modul (Dateiname enthält Bindestriche, daher importlib)."""
    spec = importlib.util.spec_from_file_location("port_killer_mcp", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def start_listener():
    """Startet einen Hilfsprozess, der auf einem freien Port lauscht; räumt danach auf.

    Aufruf: proc, port = start_listener(ignore_term=False)
    """
    started: list[subprocess.Popen] = []

    def _start(ignore_term: bool = False):
        mode = "ignore-term" if ignore_term else "normal"
        proc = subprocess.Popen(
            [sys.executable, "-c", LISTENER_CODE, mode],
            stdout=subprocess.PIPE, text=True,
        )
        started.append(proc)
        port = int(proc.stdout.readline())
        return proc, port

    yield _start

    for proc in started:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)
        proc.stdout.close()


@pytest.fixture
def free_port():
    """Ein Port, auf dem gerade niemand lauscht."""
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
