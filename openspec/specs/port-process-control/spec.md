# port-process-control Specification

## Purpose

Ermöglicht einem MCP-Client, festzustellen, welcher Prozess einen lokalen TCP-Port belegt, und diesen Prozess auf ausdrückliche Anforderung kontrolliert zu beenden, um den Port freizugeben.

## Requirements

### Requirement: Port-Belegung prüfen
Der Server SHALL ein Tool `check_port` bereitstellen, das für einen gegebenen TCP-Port alle Prozesse ermittelt, die auf diesem Port im Zustand LISTEN lauschen. Für jeden Prozess MUST die Antwort PID, Prozessname, Kommandozeile und Benutzer enthalten. Das Tool MUST keine Prozesse verändern.

#### Scenario: Port ist belegt
- **GIVEN** ein Prozess lauscht auf TCP-Port 8080
- **WHEN** der Client `check_port` mit `port=8080` aufruft
- **THEN** meldet die Antwort `in_use: true`
- **AND** enthält einen Eintrag mit PID, Name, Kommandozeile und Benutzer dieses Prozesses

#### Scenario: Port ist frei
- **GIVEN** kein Prozess lauscht auf TCP-Port 8080
- **WHEN** der Client `check_port` mit `port=8080` aufruft
- **THEN** meldet die Antwort `in_use: false` mit leerer Prozessliste

#### Scenario: Mehrere Prozesse auf demselben Port
- **GIVEN** zwei Prozesse lauschen auf TCP-Port 8080 (z. B. IPv4 und IPv6 oder Master/Worker)
- **WHEN** der Client `check_port` mit `port=8080` aufruft
- **THEN** enthält die Antwort jeden Prozess genau einmal, auch wenn er mehrere Sockets hält

### Requirement: Port-Eingabe validieren
Beide Tools MUST den Parameter `port` als Ganzzahl im Bereich 1 bis 65535 akzeptieren und andere Werte mit einer verständlichen Fehlermeldung ablehnen, ohne eine Prozessabfrage oder ein Signal auszulösen.

#### Scenario: Ungültiger Port
- **WHEN** der Client `check_port` oder `kill_port` mit `port=70000` aufruft
- **THEN** liefert der Server einen Tool-Fehler, der den gültigen Bereich 1–65535 nennt
- **AND** es wird kein Prozess abgefragt oder beendet

### Requirement: Prozess auf Port beenden
Der Server SHALL ein Tool `kill_port` bereitstellen, das alle auf dem Port lauschenden Prozesse beendet. Standardmäßig MUST es SIGTERM senden und bis zu einem Timeout warten. Mit `force=true` MUST es Prozesse, die nach dem Timeout noch leben, mit SIGKILL beenden.

#### Scenario: Prozess reagiert auf SIGTERM
- **GIVEN** ein Prozess des aktuellen Benutzers lauscht auf TCP-Port 8080 und beendet sich bei SIGTERM
- **WHEN** der Client `kill_port` mit `port=8080` aufruft
- **THEN** wird der Prozess beendet
- **AND** die Antwort meldet für diese PID das Ergebnis `terminated` und `port_free: true`

#### Scenario: Prozess ignoriert SIGTERM ohne force
- **GIVEN** ein Prozess auf TCP-Port 8080 ignoriert SIGTERM
- **WHEN** der Client `kill_port` mit `port=8080` und ohne `force` aufruft
- **THEN** meldet die Antwort für diese PID das Ergebnis `still_running` und `port_free: false`
- **AND** die Antwort weist darauf hin, dass `force=true` den Prozess erzwungen beendet

#### Scenario: Prozess ignoriert SIGTERM mit force
- **GIVEN** ein Prozess auf TCP-Port 8080 ignoriert SIGTERM
- **WHEN** der Client `kill_port` mit `port=8080` und `force=true` aufruft
- **THEN** wird der Prozess nach dem Timeout mit SIGKILL beendet
- **AND** die Antwort meldet für diese PID das Ergebnis `killed` und `port_free: true`

#### Scenario: Kein Prozess auf dem Port
- **GIVEN** kein Prozess lauscht auf TCP-Port 8080
- **WHEN** der Client `kill_port` mit `port=8080` aufruft
- **THEN** sendet der Server kein Signal
- **AND** die Antwort meldet `port_free: true` mit leerer Ergebnisliste

### Requirement: Geschützte Prozesse nicht beenden
`kill_port` MUST sich weigern, den eigenen Serverprozess, alle seine Vorfahren (Elternprozess, z. B. ein Launcher wie `uv`, und darüber der MCP-Client) und PID 1 zu beenden. Ein abgelehnter Prozess MUST in der Antwort mit dem Ergebnis `refused` und Begründung erscheinen; andere Prozesse auf dem Port werden weiterhin behandelt.

#### Scenario: Eigener Elternprozess lauscht auf dem Port
- **GIVEN** der Elternprozess des Servers lauscht auf TCP-Port 8080
- **WHEN** der Client `kill_port` mit `port=8080` aufruft
- **THEN** erhält der Elternprozess kein Signal
- **AND** die Antwort meldet für diese PID das Ergebnis `refused` mit Begründung

#### Scenario: MCP-Client als Großelternprozess lauscht auf dem Port
- **GIVEN** der Server läuft als Kind eines Launchers (z. B. `uv run`), und der MCP-Client darüber lauscht auf TCP-Port 8080
- **WHEN** der Client `kill_port` mit `port=8080` aufruft
- **THEN** erhält der MCP-Client kein Signal
- **AND** die Antwort meldet für diese PID das Ergebnis `refused` mit Begründung

### Requirement: Fehlende Berechtigung melden
Kann ein Prozess mangels Rechten nicht beendet werden (z. B. Prozess eines anderen Benutzers), MUST `kill_port` dies pro PID mit dem Ergebnis `permission_denied` melden, statt abzubrechen. Der Server MUST keine Rechte eskalieren (kein `sudo`).

#### Scenario: Fremder Prozess auf dem Port
- **GIVEN** ein Prozess von `root` lauscht auf TCP-Port 80 und der Server läuft als normaler Benutzer
- **WHEN** der Client `kill_port` mit `port=80` aufruft
- **THEN** meldet die Antwort für diese PID das Ergebnis `permission_denied`
- **AND** der Server versucht keine Rechteausweitung

### Requirement: Tool-Verhalten für Clients kennzeichnen
Der Server MUST `check_port` als nur-lesend und `kill_port` als destruktiv kennzeichnen, damit MCP-Clients vor einem `kill_port`-Aufruf eine Bestätigung einholen können.

#### Scenario: Tool-Liste abrufen
- **WHEN** der Client `tools/list` aufruft
- **THEN** trägt `check_port` die Annotation `readOnlyHint: true`
- **AND** `kill_port` trägt `readOnlyHint: false` und `destructiveHint: true`

### Requirement: Fehlendes Systemwerkzeug melden
Steht das zur Port-Ermittlung benötigte Systemwerkzeug nicht zur Verfügung, MUST jedes Tool einen verständlichen Fehler liefern, der das fehlende Werkzeug benennt, statt fälschlich „Port frei“ zu melden.

#### Scenario: lsof nicht installiert
- **GIVEN** das System hat kein `lsof` im `PATH`
- **WHEN** der Client `check_port` mit `port=8080` aufruft
- **THEN** liefert der Server einen Tool-Fehler, der `lsof` als fehlende Voraussetzung nennt

### Requirement: Nutzungshinweise beim Verbindungsaufbau senden
Der Server MUST in der Antwort auf `initialize` ein Feld `instructions` senden. Die Hinweise MUST `check_port` als bevorzugtes Mittel für Fragen zur Belegung lokaler TCP-Ports nennen, vor Systembefehlen wie `lsof` oder `netstat`. Sie MUST festhalten, dass `kill_port` nur auf ausdrückliche Anforderung des Benutzers aufgerufen wird.

#### Scenario: Client verbindet sich
- **WHEN** ein MCP-Client die Verbindung mit `initialize` aufbaut
- **THEN** enthält die Antwort ein nicht leeres Feld `instructions`
- **AND** die Hinweise nennen `check_port` sowie `lsof` als Befehl, den das Tool ersetzt
- **AND** die Hinweise nennen `kill_port` mit der Einschränkung, es nur auf ausdrückliche Anforderung aufzurufen

### Requirement: Anwendungsfall in der Tool-Beschreibung nennen
Die Beschreibung von `check_port` in `tools/list` MUST typische Fragen nennen, für die das Tool gedacht ist, etwa „was läuft auf Port X“ oder „Port belegt“. Sie MUST `lsof` als Befehl nennen, den das Tool ersetzt. So finden Clients mit Keyword-Suche über Tool-Beschreibungen das Tool.

#### Scenario: Tool-Liste abrufen
- **WHEN** der Client `tools/list` aufruft
- **THEN** enthält die Beschreibung von `check_port` die Begriffe „was läuft auf Port“ und „belegt“
- **AND** die Beschreibung nennt `lsof`
