# Spec Delta

## ADDED Requirements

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
