# heimserver

Ein selbst gehosteter 24/7-Server für **lokale KI, NAS und Smart Home** – alles bleibt im eigenen
Netz. Ziel: so viel Alltagsarbeit wie möglich mit offenen Modellen lokal erledigen und Claude nur
noch für die schwersten Aufgaben (ohne Kundendaten) nutzen.

| Ordner | Inhalt |
|---|---|
| [`docs/plan.md`](docs/plan.md) | Hardware-Stufen, Software, Modelle, Fahrplan |
| [`docs/opencode.md`](docs/opencode.md) | OpenCode als lokaler Claude-Code-Ersatz einrichten |
| [`docs/auswertung.md`](docs/auswertung.md) | Messergebnisse: Was bringen welche Hebel? |
| [`secbench/`](secbench/) | Testsammlung: misst, wie gut Modelle Sicherheitslücken finden – inkl. Strategien (Werkzeug-Hinweise, Mehrheitsentscheid, Gegenprüfung, CWE-Liste) |
| [`recherche/`](recherche/) | MCP-Server: lokale Wissensdatenbank, SearXNG-Suche, Seitenabruf mit Domain-Freigabeliste und Kundenmodus |
| [`config/`](config/) | Vorlagen: OpenCode (global), LiteLLM, recherche |

Im Repo **Cybersec** (Branch mit dem Ausbau): `secassist` mit Modell-Schalter (Claude ↔ lokal) und
Kundendaten-Regel, `AGENTS.md`, OpenCode-Agenten, Befehle und Scope-Guard-Plugin.

## Stand der Bausteine

| Baustein | Stand |
|---|---|
| secbench + Strategien | ✅ fertig, getestet, mit lokalem Testmodell gemessen |
| secassist: lokales Modell + Kundendaten-Regel | ✅ fertig, getestet |
| AGENTS.md, OpenCode-Agenten, Befehle, Scope-Guard-Plugin | ✅ fertig, mit OpenCode 1.19.6 geladen und getestet |
| recherche (MCP) | ✅ fertig, getestet, Verbindung mit OpenCode geprüft |
| LiteLLM-Vorlage | 📝 Vorlage – auf dem Server prüfen |
| Auf dem Server mit Strata/Flash-Next messen | ⏳ wenn die Hardware steht |

## Tests

```bash
(cd secbench && pip install -e '.[dev]' && pytest -q)
(cd recherche && pip install -e '.[mcp,dev]' && pytest -q)
```
