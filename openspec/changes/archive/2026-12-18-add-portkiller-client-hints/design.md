# Design

## Context

Der Server erzeugt seine Instanz mit `FastMCP("port-killer")` und setzt kein `instructions`. Claude Code zeigt Server-`instructions` beim Sessionstart im System-Prompt an. Tool-Beschreibungen deferred Tools sieht das Modell erst, nachdem es das Tool per Suche geladen hat. Motivation: siehe proposal.md, Abschnitt „Why“.

```
Sessionstart                        nach ToolSearch
+---------------------------+       +---------------------------+
| Server-instructions       |       | Tool-Beschreibung         |
|  --> entscheidet, OB das  |       |  --> entscheidet, WIE das |
|      Tool gewählt wird    |       |      Tool genutzt wird    |
+---------------------------+       +---------------------------+
```

## Goals / Non-Goals

**Goals:**
- Das Modell wählt `check_port` bei Port-Fragen ohne zusätzliche Konfiguration im Client.
- Die Keyword-Suche des Clients findet `check_port` über deutsche und englische Begriffe.

**Non-Goals:**
- Keine Änderung an Verhalten, Parametern oder Antworten der Tools.
- Keine Erzwingung im Server. Hinweise sind Empfehlungen; die bestehenden Schutzregeln von `kill_port` bleiben die eigentliche Absicherung.

## Decisions

**`instructions` als Keyword-Argument an `FastMCP` übergeben.**
`FastMCP("port-killer", instructions=INSTRUCTIONS)`. In SDK-Version 1 ist `instructions` der zweite Positionsparameter. Ab Version 2 steht dort `title`, und ein positional übergebener Text landete still in `serverInfo.title`. Das Keyword-Argument funktioniert in beiden Versionen. Alternative: positional übergeben. Verworfen, weil ein späteres SDK-Upgrade die Hinweise unbemerkt entfernen würde.

**Hinweistext als Modulkonstante `INSTRUCTIONS`.**
Der Text steht einmal im Code, und Tests können ihn direkt prüfen. Inhalt sinngemäß, auf Deutsch mit den Fachbegriffen im Original:
- Für Fragen, welcher Prozess einen lokalen TCP-Port belegt („was läuft auf Port 8080“), `check_port` verwenden statt `lsof`, `netstat` oder `ss`.
- `kill_port` nur aufrufen, wenn der Benutzer ausdrücklich verlangt, den Prozess zu beenden; vorher mit `check_port` zeigen, was betroffen ist.

Alternative: Englischer Text. Verworfen, weil Spec und Docstrings des Servers deutsch sind. Die Suchbegriffe `lsof` und `netstat` sind sprachunabhängig.

**Docstring von `check_port` um eine Zeile „Verwenden für …“ ergänzen.**
Die erste Zeile bleibt unverändert, damit Clients mit gekürzten Beschreibungen weiter den Zweck sehen. Ergänzt wird eine Zeile mit den Begriffen „was läuft auf Port“, „Port belegt“ und `lsof`/`netstat`. Alternative: Begriffe in den Titel „Port prüfen“ aufnehmen. Verworfen, weil Titel kurz bleiben sollen und nicht alle Clients sie durchsuchen.

## Risks / Trade-offs

- [Das Modell ignoriert die Hinweise trotzdem] → Hinweise sind die stärkste Stelle, die der Server beeinflussen kann. Ein Hinweis in `CLAUDE.md` bleibt als Rückfall für einzelne Projekte möglich, gehört aber nicht zu dieser Change.
- [Lange `instructions` kosten in jeder Session Kontext] → Text auf zwei bis drei Sätze begrenzen.
- [Tests auf Wortlaut sind brüchig] → Tests prüfen nur die Schlüsselbegriffe aus der Spec, nicht den ganzen Text.

## Migration Plan

Kein Datenbestand betroffen. Nach dem Deployment den Server neu verbinden, in Claude Code per neuer Session oder über `/mcp`. Rückbau: Keyword-Argument und Docstring-Zeile entfernen.
