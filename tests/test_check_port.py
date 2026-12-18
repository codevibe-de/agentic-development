import asyncio
import getpass
import json
import subprocess

import pytest


def call_tool(pk, name, arguments):
    """Ruft ein Tool über die FastMCP-Instanz auf und liefert die JSON-Antwort als dict."""
    content = asyncio.run(pk.mcp.call_tool(name, arguments))
    return json.loads(content[0].text)


# --- 2.1 Port-Validierung ---------------------------------------------------

@pytest.mark.parametrize("bad", [0, 70000, -1, "8080", 80.5, True, None])
def test_invalid_port_is_rejected_without_lsof(pk, monkeypatch, bad):
    def no_subprocess(*args, **kwargs):
        raise AssertionError("lsof darf bei ungültigem Port nicht aufgerufen werden")

    monkeypatch.setattr(pk.subprocess, "run", no_subprocess)
    with pytest.raises(pk.ToolError, match="1–65535"):
        pk.validate_port(bad)


@pytest.mark.parametrize("tool", ["check_port", "kill_port"])
def test_tools_reject_out_of_range_port(pk, monkeypatch, tool):
    def no_subprocess(*args, **kwargs):
        raise AssertionError("lsof darf bei ungültigem Port nicht aufgerufen werden")

    monkeypatch.setattr(pk.subprocess, "run", no_subprocess)
    with pytest.raises(pk.ToolError, match="1–65535"):
        asyncio.run(pk.mcp.call_tool(tool, {"port": 70000}))


@pytest.mark.parametrize("good", [1, 8080, 65535])
def test_valid_port_is_accepted(pk, good):
    assert pk.validate_port(good) == good


# --- 2.2 find_listeners -----------------------------------------------------

def test_find_listeners_reports_process(pk, start_listener):
    proc, port = start_listener()
    listeners = pk.find_listeners(port)

    assert len(listeners) == 1
    entry = listeners[0]
    assert entry["pid"] == proc.pid
    assert entry["name"].lower().startswith("python")
    assert "socket" in entry["command"]  # Kommandozeile enthält den -c-Code
    assert entry["user"] == getpass.getuser()


def test_find_listeners_free_port_is_empty(pk, free_port):
    assert pk.find_listeners(free_port) == []


def test_find_listeners_deduplicates_by_pid(pk, monkeypatch):
    lsof_output = "p4242\ncnode\nu501\nLalice\nf20\nf21\np4343\ncnode\nu501\nLalice\nf7\n"

    def fake_run(cmd, **kwargs):
        if cmd[0] == "lsof":
            return subprocess.CompletedProcess(cmd, 0, lsof_output, "")
        return subprocess.CompletedProcess(cmd, 0, f"node server.js --pid {cmd[-1]}\n", "")

    monkeypatch.setattr(pk.subprocess, "run", fake_run)
    listeners = pk.find_listeners(3000)

    assert [p["pid"] for p in listeners] == [4242, 4343]
    assert listeners[0] == {"pid": 4242, "name": "node", "user": "alice",
                            "command": "node server.js --pid 4242"}


# --- 2.3 Fehlerpfade --------------------------------------------------------

def test_missing_lsof_is_reported(pk, monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    with pytest.raises(pk.ToolError, match="`lsof` nicht gefunden"):
        pk.find_listeners(8080)


def test_missing_lsof_is_tool_error_not_port_free(pk, monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    with pytest.raises(pk.ToolError, match="lsof"):
        asyncio.run(pk.mcp.call_tool("check_port", {"port": 8080}))


def test_lsof_timeout_is_reported(pk, monkeypatch):
    def slow_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))

    monkeypatch.setattr(pk.subprocess, "run", slow_run)
    with pytest.raises(pk.ToolError, match="nicht innerhalb von 10 s"):
        pk.find_listeners(8080)


def test_lsof_failure_is_reported(pk, monkeypatch):
    def failing_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, "", "lsof: illegal option")

    monkeypatch.setattr(pk.subprocess, "run", failing_run)
    with pytest.raises(pk.ToolError, match="fehlgeschlagen"):
        pk.find_listeners(8080)


# --- 2.4 Tool check_port ----------------------------------------------------

def test_check_port_in_use(pk, start_listener):
    proc, port = start_listener()
    result = call_tool(pk, "check_port", {"port": port})

    assert result["port"] == port
    assert result["in_use"] is True
    assert [p["pid"] for p in result["processes"]] == [proc.pid]
    assert set(result["processes"][0]) == {"pid", "name", "command", "user"}
    assert proc.poll() is None  # check_port verändert nichts


def test_check_port_free(pk, free_port):
    assert call_tool(pk, "check_port", {"port": free_port}) == {
        "port": free_port, "in_use": False, "processes": []
    }
