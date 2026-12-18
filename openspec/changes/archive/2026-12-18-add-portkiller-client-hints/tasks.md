# Tasks

## 1. Server-Hinweise (`instructions`)

- [x] 1.1 Modulkonstante `INSTRUCTIONS` in `port-killer-mcp.py` anlegen und als Keyword-Argument an `FastMCP("port-killer", instructions=INSTRUCTIONS)` übergeben; Test in `tests/test_client_hints.py`: `pk.mcp.instructions` ist nicht leer und enthält `check_port`, `lsof` und `kill_port`
- [x] 1.2 Test über einen echten Verbindungsaufbau ergänzen: SDK-Client (`mcp.client.stdio`) startet `uv run port-killer-mcp.py`, ruft `initialize` auf und prüft, dass das Ergebnis `instructions` mit `check_port` enthält; prüfen mit `uv run --with pytest --with "mcp>=1.2,<2" pytest tests -q`
- [x] 1.3 Modul-Docstring von `port-killer-mcp.py` um einen Satz zu den Server-Hinweisen ergänzen und prüfen, dass er den Text in `INSTRUCTIONS` korrekt beschreibt

## 2. Tool-Beschreibung von `check_port`

- [x] 2.1 Docstring von `check_port` um eine Zeile mit „was läuft auf Port“, „Port belegt“ und `lsof`/`netstat` ergänzen, erste Zeile unverändert lassen; Test: Beschreibung aus `pk.mcp.list_tools()` enthält „was läuft auf Port“, „belegt“ und `lsof`
- [x] 2.2 Bestehende Tests in `tests/test_check_port.py` und `tests/test_kill_port.py` ausführen und bestätigen, dass sie unverändert grün sind

## 3. Integration

- [ ] 3.1 Server in Claude Code neu verbinden und in einer neuen Session prüfen, dass im System-Prompt unter „MCP Server Instructions“ ein Eintrag für `portkiller` erscheint; anschließend „Was läuft auf Port 8080?“ fragen und bestätigen, dass `check_port` statt `lsof` aufgerufen wird
- [x] 3.2 `openspec validate add-portkiller-client-hints --strict` ausführen und fehlerfrei abschließen

## Workflow follow-up

- Change nach erfolgreicher Umsetzung archivieren und dabei die Spec `port-process-control` aktualisieren.
- Docker-Erkennung als eigene Change anlegen.
