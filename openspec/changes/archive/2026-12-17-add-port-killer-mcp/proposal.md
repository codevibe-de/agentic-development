# Proposal

## Why

Beim lokalen Entwickeln blockieren häufig vergessene Dev-Server, Debugger oder Hintergrundprozesse einen Port (z. B. `3000`, `8080`). Ein Agent kann das heute nur über frei formulierte Shell-Befehle (`lsof`, `kill`) lösen – plattformabhängig, schwer nachvollziehbar und ohne klare Trennung zwischen „nur nachsehen“ und „Prozess beenden“. Ein dedizierter MCP-Server bietet beides als eng umrissene, gut beschriebene Tools an.

## What Changes

- Neuer eigenständiger MCP-Server `port-killer-mcp.py` im Repo-Root (stdio-Transport, analog zu `weather-mcp.py`), startbar per `uv run`.
- Neues Tool **`check_port`** (rein lesend): meldet, ob auf einem gegebenen TCP-Port ein Prozess lauscht, und liefert PID, Prozessname, Kommandozeile und Benutzer.
- Neues Tool **`kill_port`** (destruktiv): beendet auf ausdrückliche Anforderung den bzw. die Prozesse, die auf dem Port lauschen – zuerst höflich (SIGTERM), optional erzwungen (SIGKILL) – und bestätigt anschließend, ob der Port frei ist.
- Schutzregeln: Eingabevalidierung des Ports, keine Beendigung des Servers selbst, seines Elternprozesses oder von PID 1; klare Fehlermeldungen bei fehlenden Rechten.
- Kurze Dokumentation zur Einbindung in Claude Code (`claude mcp add …`).

## Capabilities

### New Capabilities

- `port-process-control`: Erkennen von Prozessen, die auf einem lokalen TCP-Port lauschen, und deren kontrolliertes Beenden auf Anforderung, bereitgestellt als MCP-Tools.

### Modified Capabilities

_Keine._

## Impact

- **Code:** neue Datei `port-killer-mcp.py`, neue Tests unter `tests/`.
- **Abhängigkeiten:** `mcp` (offizielles Python-SDK) als PEP-723-Inline-Dependency des Skripts; `pytest` nur für Tests. `pyproject.toml` bleibt unverändert, außer eine Test-Dependency-Gruppe wird ergänzt.
- **Systemvoraussetzungen:** macOS oder Linux mit verfügbarem `lsof`. Windows ist nicht Teil dieser Änderung.
- **Sicherheit:** `kill_port` kann beliebige Prozesse des aktuellen Benutzers beenden. Das Tool wird als destruktiv annotiert, damit MCP-Clients vor dem Aufruf nachfragen.
