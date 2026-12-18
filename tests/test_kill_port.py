import asyncio
import json
import os

import pytest


def call_tool(pk, name, arguments):
    content = asyncio.run(pk.mcp.call_tool(name, arguments))
    return json.loads(content[0].text)


@pytest.fixture
def kill_calls(monkeypatch):
    """Zeichnet os.kill-Aufrufe auf, ohne Signale zu senden."""
    calls = []

    def fake_kill(pid, sig):
        calls.append((pid, sig))

    monkeypatch.setattr(os, "kill", fake_kill)
    return calls


def fake_listeners(pk, monkeypatch, first, after=None):
    """find_listeners liefert beim ersten Aufruf `first`, danach `after` (Default: `first`)."""
    calls = {"n": 0}

    def fake(port):
        calls["n"] += 1
        return first if calls["n"] == 1 else (first if after is None else after)

    monkeypatch.setattr(pk, "find_listeners", fake)


def entry(pid, name="proc"):
    return {"pid": pid, "name": name, "user": "u", "command": name}


# --- 3.1 Geschützte Prozesse ------------------------------------------------

def test_protected_pids_are_refused_without_signal(pk, monkeypatch, kill_calls):
    grandparent = next(iter(pk._ancestor_pids(os.getpid()) - {os.getppid()}), None)
    protected = [os.getpid(), os.getppid(), 1] + ([grandparent] if grandparent else [])
    fake_listeners(pk, monkeypatch, [entry(p) for p in protected])

    result = call_tool(pk, "kill_port", {"port": 8080})

    assert kill_calls == []
    assert [r["pid"] for r in result["results"]] == protected
    assert all(r["result"] == "refused" and r["detail"] for r in result["results"])
    assert result["port_free"] is False


def test_other_processes_are_still_handled_next_to_refused(pk, monkeypatch, start_listener):
    proc, port = start_listener()
    real = pk.find_listeners(port)
    fake_listeners(pk, monkeypatch, [entry(os.getppid(), "client")] + real, after=[])

    result = call_tool(pk, "kill_port", {"port": port, "timeout_seconds": 2})

    by_pid = {r["pid"]: r["result"] for r in result["results"]}
    assert by_pid == {os.getppid(): "refused", proc.pid: "terminated"}


def test_protection_reason_allows_unrelated_pid(pk, start_listener):
    proc, _ = start_listener()
    assert pk.protection_reason(proc.pid) is None


# --- 3.2 terminate ----------------------------------------------------------

def test_terminate_normal_process(pk, start_listener):
    proc, _ = start_listener()
    assert pk.terminate(proc.pid, force=False, timeout=2.0) == {"pid": proc.pid, "result": "terminated"}


def test_terminate_ignoring_process_without_force(pk, start_listener):
    proc, _ = start_listener(ignore_term=True)
    outcome = pk.terminate(proc.pid, force=False, timeout=0.5)
    assert outcome["result"] == "still_running"
    assert proc.poll() is None


def test_terminate_ignoring_process_with_force(pk, start_listener):
    proc, _ = start_listener(ignore_term=True)
    assert pk.terminate(proc.pid, force=True, timeout=0.5) == {"pid": proc.pid, "result": "killed"}


def test_terminate_permission_denied(pk, monkeypatch):
    def denied(pid, sig):
        raise PermissionError

    monkeypatch.setattr(os, "kill", denied)
    assert pk.terminate(4242, force=True, timeout=0.5)["result"] == "permission_denied"


def test_terminate_already_gone(pk, monkeypatch):
    def gone(pid, sig):
        raise ProcessLookupError

    monkeypatch.setattr(os, "kill", gone)
    assert pk.terminate(4242, force=False, timeout=0.5) == {"pid": 4242, "result": "already_gone"}


# --- 3.3 Tool kill_port -----------------------------------------------------

def test_kill_port_frees_port(pk, start_listener):
    proc, port = start_listener()
    result = call_tool(pk, "kill_port", {"port": port})

    assert result["port_free"] is True
    assert result["results"] == [{"name": result["results"][0]["name"], "pid": proc.pid, "result": "terminated"}]
    assert "hint" not in result


def test_kill_port_without_force_hints_at_force(pk, start_listener):
    proc, port = start_listener(ignore_term=True)
    result = call_tool(pk, "kill_port", {"port": port, "timeout_seconds": 0.5})

    assert result["results"][0]["result"] == "still_running"
    assert result["port_free"] is False
    assert "force=true" in result["hint"]


def test_kill_port_with_force_kills(pk, start_listener):
    proc, port = start_listener(ignore_term=True)
    result = call_tool(pk, "kill_port", {"port": port, "force": True, "timeout_seconds": 0.5})

    assert result["results"][0]["result"] == "killed"
    assert result["port_free"] is True


def test_kill_port_on_free_port_sends_no_signal(pk, free_port, kill_calls):
    result = call_tool(pk, "kill_port", {"port": free_port})
    assert kill_calls == []
    assert result == {"port": free_port, "results": [], "port_free": True}


@pytest.mark.parametrize("bad", [0.1, 31, -1])
def test_kill_port_rejects_bad_timeout(pk, free_port, bad, kill_calls):
    with pytest.raises(pk.ToolError, match="timeout_seconds"):
        asyncio.run(pk.mcp.call_tool("kill_port", {"port": free_port, "timeout_seconds": bad}))
    assert kill_calls == []


def test_tool_annotations(pk):
    tools = {t.name: t.annotations for t in asyncio.run(pk.mcp.list_tools())}

    assert tools["check_port"].readOnlyHint is True
    assert tools["kill_port"].readOnlyHint is False
    assert tools["kill_port"].destructiveHint is True
