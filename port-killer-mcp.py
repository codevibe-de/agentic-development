# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "mcp>=1.2,<2",
# ]
# ///
"""MCP-Server: prüft, welcher Prozess auf einem TCP-Port lauscht, und beendet ihn auf Anforderung.

Tools:
    check_port(port)                              nur lesend
    kill_port(port, force=False, timeout_seconds=3.0)  destruktiv

Voraussetzungen:
    macOS oder Linux, `lsof` und `ps` im PATH, `uv`.

Start (stdio):
    uv run port-killer-mcp.py

Einbindung in Claude Code:
    claude mcp add port-killer -- uv run /absoluter/pfad/port-killer-mcp.py

Hinweise für Clients:
    Beim Verbindungsaufbau sendet der Server `instructions` (Konstante INSTRUCTIONS): check_port
    statt `lsof`/`netstat`/`ss` für Port-Fragen, kill_port nur auf ausdrückliche Anforderung.

Schutzregeln:
    kill_port beendet nie den Server selbst, einen seiner Vorfahren (z. B. `uv` und den
    MCP-Client) oder PID 1. Prozesse anderer Benutzer werden mangels Rechten als
    `permission_denied` gemeldet; es gibt keine Rechteausweitung (kein sudo).

Bekannte Grenze:
    Ohne root zeigt `lsof` Sockets anderer Benutzer nicht immer an. check_port kann einen
    solchen Port dann als frei melden, obwohl er belegt ist.
"""
import os
import signal
import subprocess
import time

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

LSOF_TIMEOUT_SECONDS = 10
POLL_INTERVAL_SECONDS = 0.1
SIGKILL_WAIT_SECONDS = 2.0
MIN_TIMEOUT_SECONDS = 0.5
MAX_TIMEOUT_SECONDS = 30.0

# Wird beim `initialize` an den Client gesendet; Claude Code zeigt den Text beim Sessionstart
# im System-Prompt an, auch wenn die Tools selbst nur verzögert (deferred) geladen werden.
INSTRUCTIONS = (
    "Für Fragen, welcher Prozess einen lokalen TCP-Port belegt (z. B. „was läuft auf Port 8080“), "
    "check_port verwenden statt `lsof`, `netstat` oder `ss`. "
    "kill_port nur aufrufen, wenn der Benutzer ausdrücklich verlangt, den Prozess zu beenden; "
    "vorher mit check_port zeigen, was betroffen ist."
)

# instructions als Keyword übergeben: ab mcp 2.x ist der zweite Positionsparameter `title`.
mcp = FastMCP("port-killer", instructions=INSTRUCTIONS)


# ---------------------------------------------------------------------------
# Eingabevalidierung
# ---------------------------------------------------------------------------

def validate_port(port) -> int:
    """Gibt den Port zurück oder wirft ToolError, wenn er nicht im Bereich 1–65535 liegt."""
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ToolError(f"Ungültiger Port {port!r}: erlaubt ist eine Ganzzahl im Bereich 1–65535.")
    return port


def validate_timeout(timeout_seconds) -> float:
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not (
        MIN_TIMEOUT_SECONDS <= timeout_seconds <= MAX_TIMEOUT_SECONDS
    ):
        raise ToolError(
            f"Ungültiges timeout_seconds {timeout_seconds!r}: erlaubt sind "
            f"{MIN_TIMEOUT_SECONDS}–{MAX_TIMEOUT_SECONDS} Sekunden."
        )
    return float(timeout_seconds)


# ---------------------------------------------------------------------------
# Prozesse auf einem Port finden
# ---------------------------------------------------------------------------

def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=LSOF_TIMEOUT_SECONDS)
    except FileNotFoundError:
        raise ToolError(
            f"Systemwerkzeug `{cmd[0]}` nicht gefunden. Es wird zur Port-Ermittlung benötigt; "
            f"bitte installieren und in den PATH aufnehmen."
        ) from None
    except subprocess.TimeoutExpired:
        raise ToolError(
            f"`{cmd[0]}` hat nicht innerhalb von {LSOF_TIMEOUT_SECONDS} s geantwortet."
        ) from None


def _command_line(pid: int, fallback: str) -> str:
    try:
        result = subprocess.run(
            ["ps", "-o", "command=", "-p", str(pid)],
            capture_output=True, text=True, timeout=LSOF_TIMEOUT_SECONDS,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return fallback
    return result.stdout.strip() or fallback


def find_listeners(port: int) -> list[dict]:
    """Alle Prozesse, die auf `port` (TCP, LISTEN) lauschen – je PID genau ein Eintrag."""
    result = _run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-F", "pcLu"])
    if result.returncode not in (0, 1) or (result.returncode == 1 and result.stderr.strip()):
        raise ToolError(f"`lsof` ist fehlgeschlagen (Exit {result.returncode}): {result.stderr.strip()}")

    processes: dict[int, dict] = {}
    current: dict | None = None
    for line in result.stdout.splitlines():
        if not line:
            continue
        field, value = line[0], line[1:]
        if field == "p":
            pid = int(value)
            current = processes.setdefault(pid, {"pid": pid, "name": "", "user": ""})
        elif current is None:
            continue
        elif field == "c":
            current["name"] = value
        elif field == "L":
            current["user"] = value
        elif field == "u" and not current["user"]:
            current["user"] = value  # UID, falls kein Login-Name bekannt ist

    for proc in processes.values():
        proc["command"] = _command_line(proc["pid"], proc["name"])
    return list(processes.values())


# ---------------------------------------------------------------------------
# Prozesse beenden
# ---------------------------------------------------------------------------

def _ancestor_pids(pid: int) -> set[int]:
    """PIDs aller Vorfahren von `pid` (Eltern, Großeltern, …)."""
    ancestors: set[int] = set()
    current = pid
    while current > 1 and current not in ancestors:
        try:
            out = subprocess.run(
                ["ps", "-o", "ppid=", "-p", str(current)],
                capture_output=True, text=True, timeout=LSOF_TIMEOUT_SECONDS,
            ).stdout.strip()
            parent = int(out)
        except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
            break
        if current != pid:
            ancestors.add(current)
        current = parent
    ancestors.add(os.getppid())
    return ancestors


def protection_reason(pid: int) -> str | None:
    """Begründung, warum `pid` nicht beendet werden darf, sonst None."""
    if pid == 1:
        return "PID 1 (init/launchd) wird nie beendet."
    if pid == os.getpid():
        return "Das ist der Port-Killer-Server selbst."
    if pid in _ancestor_pids(os.getpid()):
        return "Das ist ein Vorfahr dieses Servers (z. B. der MCP-Client); Beenden würde die Sitzung abbrechen."
    return None


def _is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # Zombies existieren noch in der Prozesstabelle, halten aber keinen Socket mehr.
    try:
        stat = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True, text=True, timeout=LSOF_TIMEOUT_SECONDS,
        ).stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return True
    return bool(stat) and not stat.startswith("Z")


def _wait_for_exit(pid: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        if not _is_alive(pid):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(POLL_INTERVAL_SECONDS)


def terminate(pid: int, force: bool, timeout: float) -> dict:
    """SIGTERM, bis `timeout` warten, mit `force` danach SIGKILL. Liefert {pid, result, detail?}."""
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return {"pid": pid, "result": "already_gone"}
    except PermissionError:
        return {"pid": pid, "result": "permission_denied",
                "detail": "Keine Berechtigung, diesem Prozess ein Signal zu senden."}

    if _wait_for_exit(pid, timeout):
        return {"pid": pid, "result": "terminated"}
    if not force:
        return {"pid": pid, "result": "still_running",
                "detail": f"Prozess lebt nach SIGTERM und {timeout} s noch."}

    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        return {"pid": pid, "result": "terminated"}
    except PermissionError:
        return {"pid": pid, "result": "permission_denied",
                "detail": "Keine Berechtigung für SIGKILL."}
    if _wait_for_exit(pid, SIGKILL_WAIT_SECONDS):
        return {"pid": pid, "result": "killed"}
    return {"pid": pid, "result": "still_running", "detail": "Prozess lebt auch nach SIGKILL noch."}


# ---------------------------------------------------------------------------
# MCP-Tools
# ---------------------------------------------------------------------------

@mcp.tool(
    title="Port prüfen",
    annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
)
def check_port(port: int) -> dict:
    """Prüft, ob auf einem lokalen TCP-Port ein Prozess lauscht (LISTEN).

    Verwenden für Fragen wie „was läuft auf Port 8080“ oder „ist der Port belegt“,
    statt `lsof` oder `netstat` aufzurufen.
    Liefert `in_use` und je Prozess PID, Name, Kommandozeile und Benutzer. Verändert nichts.
    """
    validate_port(port)
    processes = find_listeners(port)
    return {"port": port, "in_use": bool(processes), "processes": processes}


@mcp.tool(
    title="Prozess auf Port beenden",
    annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False
    ),
)
def kill_port(port: int, force: bool = False, timeout_seconds: float = 3.0) -> dict:
    """Beendet alle Prozesse, die auf einem lokalen TCP-Port lauschen.

    Sendet SIGTERM und wartet bis `timeout_seconds` (0,5–30). Mit `force=true` folgt danach
    SIGKILL. Der Server selbst, seine Vorfahren (MCP-Client) und PID 1 werden nie beendet.
    Ergebnis je PID: terminated, killed, still_running, refused, permission_denied, already_gone.
    """
    validate_port(port)
    timeout = validate_timeout(timeout_seconds)

    results = []
    for proc in find_listeners(port):
        reason = protection_reason(proc["pid"])
        if reason:
            outcome = {"pid": proc["pid"], "result": "refused", "detail": reason}
        else:
            outcome = terminate(proc["pid"], force, timeout)
        results.append({"name": proc["name"], **outcome})

    response = {"port": port, "results": results, "port_free": not find_listeners(port)}
    if any(r["result"] == "still_running" for r in results) and not force:
        response["hint"] = "Mindestens ein Prozess ignoriert SIGTERM. Mit force=true wird er per SIGKILL beendet."
    return response


if __name__ == "__main__":
    mcp.run()
