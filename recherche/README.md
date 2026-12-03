# recherche – Internet und Wissen für lokale Agenten, mit Leitplanken

Ein MCP-Server mit vier Werkzeugen für OpenCode, Open WebUI, Claude Code & Co.:

| Werkzeug | Was es tut | Im Kundenmodus (`offline`) |
|---|---|---|
| `kb_search` | Volltextsuche in deiner lokalen Wissensdatenbank (SAP/ABAP-Doku, OWASP, CWE, eigene Notizen) | ✅ verfügbar |
| `web_search` | Websuche über deine eigene **SearXNG**-Instanz | ❌ abgeschaltet |
| `sap_search` | **Live-Suche** in SAP Help, SAP Community, SAP-Samples (GitHub) und SAP-Notes-Titeln – nur bei Bedarf, nichts wird gespeichert | ❌ abgeschaltet |
| `fetch_page` | Seite als Text abrufen – **nur von freigegebenen Domains**, nichts wird gespeichert | ❌ abgeschaltet |

**SAP Notes:** `sap_search` liefert nur Nummer und Titel (`fetchable: false`). Die KI meldet sich nie mit
deinem SAP-Account an – du öffnest die Note selbst. GitHub-Links (SAP-Samples) werden als reiner Quelltext
gelesen. Ausprobieren: `recherche sap "RAP draft action authorization" --quelle samples`.

Leitplanken (alle getestet):
- **Domain-Freigabeliste**, auch Weiterleitungen werden geprüft; nur `https`.
- **Gesperrte Begriffe** (Kunden-/Projektnamen) gehen nie in eine Suchanfrage; Anfragen, die nach
  Quellcode aussehen oder zu lang sind, werden abgelehnt.
- **Offline-/Kundenmodus** per `offline = true` oder `RECHERCHE_OFFLINE=1`.
- Webinhalte werden als **Daten, nicht Anweisungen** markiert (Schutz vor Prompt-Injection).
- Größenlimit für abgerufene Seiten.

## Installation

```bash
cd recherche
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[mcp,dev]'
pytest -q
cp ../config/recherche.toml /srv/recherche/recherche.toml   # anpassen: block_terms, Quellen
export RECHERCHE_CONFIG=/srv/recherche/recherche.toml
recherche-sync                  # Wissensdatenbank aus den [[sources]] füllen (z. B. wöchentlich per cron)
recherche kb "dynamische WHERE-Bedingung ABAP"   # ausprobieren
```

In OpenCode einbinden: Abschnitt `mcp.recherche` in [`../config/opencode.json`](../config/opencode.json).
Geprüft mit OpenCode 1.19.6 und MCP-SDK 2.3 (Verbindung „connected“, Werkzeugaufruf funktioniert).

## SearXNG

Läuft als Docker-Container auf dem Server; in der SearXNG-Konfiguration `formats: [html, json]`
aktivieren, sonst liefert die JSON-Schnittstelle nichts. Nur im Heimnetz/Tailscale erreichbar machen.

## Hinweise

- Inhalte aus dem Internet nur für den eigenen Gebrauch speichern (Urheberrecht der Quellen).
- Die BM25-Suche braucht keine zusätzlichen Pakete und reicht für einige tausend Doku-Seiten. Eine
  Vektor-Suche kann später ergänzt werden.
