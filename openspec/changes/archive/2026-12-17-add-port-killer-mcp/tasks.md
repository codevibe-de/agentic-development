# Tasks

## 1. Grundgerüst

- [x] 1.1 `port-killer-mcp.py` mit PEP-723-Header (`mcp>=1.2,<2`), `FastMCP("port-killer")` und stdio-Start anlegen; prüfen, dass `uv run port-killer-mcp.py` startet und auf ein `initialize` über stdin antwortet
- [x] 1.2 Test-Infrastruktur anlegen: `tests/conftest.py` lädt das Skript per `importlib` und stellt eine Fixture bereit, die einen lauschenden Hilfsprozess auf einem freien Port startet (optional SIGTERM-ignorierend) und danach aufräumt; prüfen mit `uv run --with pytest --with "mcp>=1.2,<2" pytest tests -q` (leerer Lauf ohne Fehler)

## 2. Port prüfen (`check_port`)

- [x] 2.1 Port-Validierung (1–65535) implementieren; Test: `0`, `70000` und Nicht-Ganzzahl werden mit Fehlermeldung zum Bereich abgelehnt, ohne `lsof`-Aufruf (per Monkeypatch geprüft)
- [x] 2.2 `find_listeners(port)` über `lsof -nP -iTCP:<port> -sTCP:LISTEN -F pcLu` plus `ps -o command=` implementieren, nach PID dedupliziert; Tests: Hilfsprozess wird mit korrekter PID, Name, Kommandozeile und Benutzer gefunden, freier Port liefert leere Liste
- [x] 2.3 Fehlerpfade: fehlendes `lsof` (`FileNotFoundError`) und Subprozess-Timeout (10 s) werden zu verständlichen Tool-Fehlern; Tests per Monkeypatch auf `PATH` bzw. `subprocess.run`
- [x] 2.4 Tool `check_port` mit `ToolAnnotations(readOnlyHint=True)` registrieren, Rückgabe `{port, in_use, processes[]}`; Test ruft das Tool über die FastMCP-Instanz auf und prüft die Struktur für belegten und freien Port

## 3. Prozess beenden (`kill_port`)

- [x] 3.1 Schutzprüfung für eigene PID, Eltern-PID und PID 1 implementieren (Ergebnis `refused` mit Begründung); Test mit gemonkeypatchtem `find_listeners`, das diese PIDs liefert, und Nachweis, dass `os.kill` nicht aufgerufen wird
- [x] 3.2 `terminate(pid, force, timeout)` implementieren: SIGTERM, Polling alle 100 ms, optional SIGKILL; Ergebnisse `terminated`, `killed`, `still_running`, `permission_denied`, `already_gone`; Tests mit echten Hilfsprozessen: normaler Prozess ergibt `terminated`, SIGTERM-ignorierender ohne `force` ergibt `still_running`, mit `force` ergibt `killed`; `PermissionError`/`ProcessLookupError` per Monkeypatch
- [x] 3.3 Tool `kill_port(port, force=False, timeout_seconds=3.0)` mit `ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True)` registrieren; Validierung von `timeout_seconds` (0,5–30); Rückgabe `{port, results[], port_free, hint?}` mit `force`-Hinweis bei `still_running`; Tests: belegter Port wird frei, leerer Port sendet kein Signal und meldet `port_free: true`

## 4. Dokumentation und Integration

- [x] 4.1 Modul-Docstring in `port-killer-mcp.py` mit Zweck, Voraussetzungen (macOS/Linux, `lsof`), Einbindung `claude mcp add port-killer -- uv run /absoluter/pfad/port-killer-mcp.py` und bekannter Grenze (fremde Sockets ohne root unsichtbar); prüfen, dass der dokumentierte Befehl den Server in `claude mcp list` als verbunden zeigt
- [x] 4.2 End-to-End-Check: `tools/list` über einen MCP-Client (z. B. `npx @modelcontextprotocol/inspector uv run port-killer-mcp.py` oder SDK-Client im Test) zeigt beide Tools mit den Annotations laut Spec; anschließend `check_port` und `kill_port` gegen einen Hilfsprozess (`python3 -m http.server <port>` auf einem vorher als frei geprüften Port) ausführen und freien Port bestätigen
- [x] 4.3 `openspec validate add-port-killer-mcp --strict` ausführen und fehlerfrei abschließen
