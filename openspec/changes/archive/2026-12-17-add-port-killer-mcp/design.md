# Design

## Context

Das Repo enthält einzelne Demo-MCP-Server als Skripte im Root: `simple-mcp.py` (handgeschriebenes JSON-RPC über stdio) und `weather-mcp.py` (SDK-basiert, Abhängigkeiten per PEP-723-Header, Start via `uv run`). Es gibt keine bestehenden Specs und keine Tests. Python ≥ 3.12, Pakete ausschließlich über `uv`. Motivation siehe proposal.md – Why; Anforderungen siehe `specs/port-process-control/spec.md`.

## Goals / Non-Goals

**Goals:**
- Ein einzelnes, eigenständig lauffähiges Skript `port-killer-mcp.py` mit zwei Tools.
- Strukturierte Tool-Antworten (JSON-Objekte), die ein Agent zuverlässig auswerten kann.
- Logik so geschnitten, dass sie ohne MCP-Client per `pytest` testbar ist.

**Non-Goals:**
- Windows-Unterstützung.
- UDP-Ports und Ports in anderen Zuständen als LISTEN (z. B. ausgehende Verbindungen).
- Rechteausweitung (`sudo`) oder Beenden von Prozessen anderer Benutzer.
- Interaktive Bestätigung über MCP-Elicitation; die Bestätigung liegt beim Client (siehe Entscheidung 5).

## Decisions

### 1. Offizielles `mcp`-SDK mit `FastMCP`, stdio-Transport
Gleiches Muster wie `weather-mcp.py`: `from mcp.server.fastmcp import FastMCP`, Abhängigkeit `mcp>=1.2,<2` im PEP-723-Header. Start: `uv run port-killer-mcp.py`.
- *Alternative:* handgeschriebenes JSON-RPC wie `simple-mcp.py` – verworfen, weil Schema-Erzeugung, Annotations und strukturierte Ausgabe dann manuell gepflegt werden müssten.
- *Hinweis:* `weather-mcp.py` deklariert `fastmcp` als Abhängigkeit, importiert aber aus `mcp`. Das neue Skript deklariert korrekt `mcp`. Im SDK-Hauptzweig heißt die Klasse inzwischen `MCPServer`; deshalb die Obergrenze `<2`.

### 2. Port-Ermittlung über `lsof`
Aufruf: `lsof -nP -iTCP:<port> -sTCP:LISTEN -F pcLu` (maschinenlesbares Feldformat: `p`=PID, `c`=Kommando, `L`=Login, `u`=UID). Ergebnis nach PID deduplizieren. Kommandozeile pro PID über `ps -o command= -p <pid>`. Exit-Code 1 ohne Ausgabe bedeutet „nichts gefunden“; fehlendes Binary (`FileNotFoundError`) wird zum Tool-Fehler laut Spec.
- *Alternative:* `psutil.net_connections()` – verworfen: unter macOS ist die systemweite Abfrage ohne root nicht erlaubt (`AccessDenied`), und es wäre eine weitere native Abhängigkeit.
- *Alternative:* Port-Bind-Test (`socket.bind`) – verworfen: liefert nur frei/belegt, keine PID.

### 3. Beenden: SIGTERM, Polling, optional SIGKILL
Ablauf pro PID: Schutzprüfung → `os.kill(pid, SIGTERM)` → bis `timeout_seconds` (Default 3 s, Bereich 0,5–30 s) alle 100 ms mit `os.kill(pid, 0)` prüfen; ein Zombie (`ps -o stat=` beginnt mit `Z`) gilt als beendet, da er keinen Socket mehr hält. Lebt der Prozess danach noch und `force=true`, folgt `SIGKILL` und eine kurze Nachprüfung. Danach erneute `lsof`-Abfrage für `port_free`.
Ergebniswerte pro PID: `terminated`, `killed`, `still_running`, `refused`, `permission_denied`, `already_gone` (`ProcessLookupError` – Prozess war zwischen Abfrage und Signal schon weg).
- *Alternative:* direkt SIGKILL – verworfen, da Prozesse keine Chance zum Aufräumen (Lockfiles, Sockets) bekommen.

### 4. Geschützte PIDs
Gesperrt: `os.getpid()`, alle Vorfahren (Kette über `ps -o ppid=` bis PID 1) und `1`. Bei der Umsetzung zeigte sich: `uv run` ersetzt sich nicht per `exec`, sondern bleibt als Elternprozess bestehen. Der MCP-Client ist daher Großelternprozess, nicht Elternprozess. Ihn zu beenden, würde die Sitzung abbrechen – und Clients wie Claude Code lauschen selbst auf lokalen Ports (IDE-Anbindung).
- *Alternative:* zusätzlich alle Prozesse anderer Benutzer vorab sperren – nicht nötig, das Betriebssystem verweigert das Signal ohnehin (`PermissionError` → `permission_denied`).

### 5. Bestätigung über Tool-Annotations statt Elicitation
`check_port`: `ToolAnnotations(readOnlyHint=True)`. `kill_port`: `ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True)`. Claude Code und andere Clients fragen bei destruktiven Tools ohnehin nach Erlaubnis. „On demand“ ist damit durch den separaten, explizit aufzurufenden Tool-Aufruf abgedeckt.
- *Alternative:* MCP-Elicitation vor jedem Kill – verworfen, weil nicht alle Clients sie unterstützen und der Client-Permission-Dialog dieselbe Funktion erfüllt.

### 6. Code-Struktur
Ein Skript mit reinen Funktionen (`find_listeners(port)`, `terminate(pid, force, timeout)`) und dünnen Tool-Wrappern. Tests importieren das Skript per `importlib` (Dateiname enthält Bindestriche) und starten für echte Szenarien Hilfsprozesse (`python -c` mit `socket.listen` auf Port 0, optional `signal.signal(SIGTERM, SIG_IGN)`).

## Risks / Trade-offs

- [Agent beendet versehentlich einen wichtigen Prozess, z. B. eine Datenbank] → Destruktiv-Annotation erzwingt Client-Bestätigung; `check_port` zeigt Name und Kommandozeile vorher an; Default ist SIGTERM statt SIGKILL.
- [PID-Wiederverwendung zwischen Abfrage und Signal] → Zeitfenster ist sehr kurz (Millisekunden); Restrisiko wird akzeptiert.
- [`lsof` ist auf manchen Linux-Minimal-Images nicht installiert] → klarer Fehler laut Spec; Installationshinweis in der Doku.
- [`lsof` sieht Sockets fremder Benutzer ohne root nicht immer] → `check_port` kann dann „frei“ melden, obwohl der Port belegt ist. Dokumentieren; nicht im Scope.
- [Langsamer `lsof`-Aufruf auf Systemen mit vielen offenen Dateien] → Subprozess-Timeout von 10 s, danach Tool-Fehler.

## Migration Plan

Kein Migrationsbedarf: neue Datei, keine bestehenden Schnittstellen betroffen. Rückbau durch Löschen des Skripts und `claude mcp remove port-killer`.
