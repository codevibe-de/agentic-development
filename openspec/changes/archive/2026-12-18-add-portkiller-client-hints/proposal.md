# Proposal

## Why

Claude Code lädt die Tools des Port-Killer-Servers als „deferred“: Beim Sessionstart sieht das Modell nur die Tool-Namen, nicht ihre Beschreibungen. Der Server sendet keine `instructions`. Deshalb fehlt im System-Prompt jeder Hinweis, wofür `check_port` gedacht ist. Bei der Frage „Was läuft auf Port 8080?“ griff das Modell deshalb zu `lsof`, statt das vorhandene Tool zu nutzen.

## What Changes

- Der Server sendet beim Verbindungsaufbau `instructions`. Sie nennen `check_port` als erste Wahl für Fragen zur Port-Belegung, vor Systembefehlen wie `lsof` oder `netstat`. Sie halten fest, dass `kill_port` nur auf ausdrückliche Anforderung aufgerufen wird.
- Die Beschreibung von `check_port` nennt typische Formulierungen wie „Port belegt“ und „was läuft auf Port“. Sie nennt außerdem die ersetzten Befehle `lsof` und `netstat`. So findet die Tool-Suche des Clients das Tool über diese Begriffe.
- Nicht enthalten: Erkennung von Docker-Containern hinter `com.docker.backend` und das Verhalten von `kill_port` bei Docker-Ports. Dafür folgt eine eigene Change.
- Ein Hinweis in `CLAUDE.md` ist nicht vorgesehen. Die Hinweise kommen vom Server selbst und wirken damit in jedem Projekt, das ihn einbindet.

## Capabilities

### New Capabilities

Keine.

### Modified Capabilities

- `port-process-control`: Neue Requirements für Client-Hinweise. Der Server sendet `instructions`, und die Tool-Beschreibung von `check_port` nennt ihren Anwendungsfall. Bestehende Requirements bleiben unverändert.

## Impact

- `port-killer-mcp.py`: Konstruktor von `FastMCP` und Docstring von `check_port`.
- `tests/`: neue Tests für `instructions` und die Tool-Beschreibung.
- Keine neuen Abhängigkeiten. Die Version bleibt `mcp>=1.2,<2`.
- Clients sehen die neuen Hinweise erst nach einem Neustart des Servers, in Claude Code also in einer neuen Session oder über `/mcp`.
